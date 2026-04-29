"""RedisProcessor — queue worker that pulls jobs and runs MainPipeline.

Analog of polpum-kemendagri-daily-brief/source/main_processor_redis.py.
Run via: `python main_processor.py`
"""
import asyncio
import hashlib
import json
import sys
import time
import traceback
from copy import deepcopy
from typing import Any, Dict, List

import requests
from loguru import logger

# Make sibling packages importable when run as `python main_processor.py`.
import os as _os
_path_this = _os.path.dirname(_os.path.abspath(__file__))
if _path_this not in sys.path:
    sys.path.insert(0, _path_this)

from main_pipeline import MainPipeline
from tools.redis_service import RedisService


def put_logging(
    data: Dict[str, Any],
    base_url: str = "http://10.12.120.101:6601/api/gateway/update-log",
):
    payload = {
        "logId": data.get("log_id"),
        "logIndex": data.get("log_index"),
        "tags": data.get("tags"),
        "updateValue": data,
    }
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    for i in range(3):
        try:
            r = requests.put(base_url, json=payload, headers=headers, timeout=30)
            if r.status_code == 200:
                return r.json()
            logger.error(f"Attempt {i+1}: {r.status_code} – {r.text}")
        except requests.RequestException as e:
            logger.error(f"Attempt {i+1}: {e}")
    return None


class RedisProcessor:
    redis_service = RedisService()
    engine = "financial_model_gen"

    def __init__(self, num_workers: int = 5):
        self.num_workers = num_workers
        self.semaphore = asyncio.Semaphore(num_workers)
        self.pipeline = MainPipeline()

    def request(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Adds a new job to the Redis queue, ensuring uniqueness."""
        _id = data.get("id") or hashlib.sha256(str(time.time()).encode()).hexdigest()[:16]
        data["id"] = _id
        data["status"] = "processing"

        key = f"{self.engine}:process:{data['model_name']}:{data['id']}"

        if not self.redis_service.exists(key):
            for attempt in range(3):
                try:
                    self.redis_service.rpush(key, json.dumps(data))
                    logger.info(f"Data with key {key} pushed to Redis")
                    break
                except Exception as e:
                    logger.error(f"Attempt {attempt + 1}/3 failed: {e}")
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)

        return {
            "job_id": _id,
            "model_name": data.get("model_name"),
            "province": data.get("province"),
            "city": data.get("city"),
            "district": data.get("district"),
            "subdistrict": data.get("subdistrict"),
            "use_dummy": data.get("use_dummy"),
            "status": "processing",
            "tags": self.engine,
            "prod": data.get("prod", True),
        }

    async def process_task(self, key: str, data: Dict[str, Any]):
        async with self.semaphore:
            worker_id = asyncio.current_task()
            try:
                _id = data["id"]
                processed_key = f"{self.engine}:processed:{data['model_name']}:{_id}"
                logger.info(f"[Worker {worker_id}] Picked up: {key} - {_id}")

                original_data_json = json.dumps(data)

                if data["status"] != "done":
                    logger.info(f"[Worker {worker_id}] Processing {_id}...")
                    start = time.time()
                    processed_data = deepcopy(data)
                    try:
                        processed_data["financial_model_result"] = await self.pipeline.process(**data)
                        processed_data["status"] = "done"
                    except Exception:
                        logger.error(traceback.format_exc())

                    await asyncio.to_thread(
                        self.redis_service.rpush, processed_key, json.dumps(processed_data)
                    )
                    removed = await asyncio.to_thread(
                        self.redis_service.lrem, f"{self.engine}:pending", 1, original_data_json
                    )
                    if removed == 0:
                        logger.warning(f"⚠️ LREM failed for {_id}, falling back to LPOP")
                        await asyncio.to_thread(
                            self.redis_service.lpop, f"{self.engine}:pending"
                        )

                    logger.info(
                        f"[Worker {worker_id}] ✅ Finished {_id} in {time.time() - start:.2f}s"
                    )
                    await asyncio.to_thread(put_logging, data=processed_data)
                else:
                    await asyncio.to_thread(
                        self.redis_service.rpush, processed_key, json.dumps(data)
                    )
                    removed = await asyncio.to_thread(
                        self.redis_service.lrem, f"{self.engine}:pending", 1, original_data_json
                    )
                    if removed == 0:
                        await asyncio.to_thread(
                            self.redis_service.lpop, f"{self.engine}:pending"
                        )
            except Exception as e:
                logger.error(f"[Worker {worker_id}] ❌ Error processing key {key}: {e}")

    async def worker_loop(self):
        try:
            logger.info("▶️ Start queue processor...")
            while True:
                keys: List[str] = await asyncio.to_thread(
                    self.redis_service.keys, f"{self.engine}:process:*"
                )
                if not keys:
                    await asyncio.sleep(5)
                    continue

                for queue_key in keys:
                    data_json = await asyncio.to_thread(
                        self.redis_service.brpoplpush,
                        queue_key,
                        f"{self.engine}:pending",
                        5,
                    )
                    if data_json:
                        data = json.loads(data_json)
                        key = f"{self.engine}:process:{data['model_name']}:{data['id']}"
                        logger.info(f"📥 Task received from {queue_key}: {data['id']}")
                        asyncio.create_task(self.process_task(key, data))
        except KeyboardInterrupt:
            logger.info("🛑 Stopping queue processor...")

    def run(self):
        loop = asyncio.get_event_loop()
        loop.run_until_complete(self.worker_loop())

    def check_status(self, model_name: str, job_id: str):
        key = f"{self.engine}:processed:{model_name}:{job_id}"
        data_list = self.redis_service.lrange(key, 0, -1)
        if data_list:
            statuses = [json.loads(x)["status"] for x in data_list]
            return statuses if any(s != "done" for s in statuses) else "done"
        return "processing"

    def check_data(self, model_name: str, job_id: str):
        key = f"{self.engine}:processed:{model_name}:{job_id}"
        data_list = self.redis_service.lrange(key, 0, -1)
        result_check_data = [json.loads(d) for d in data_list] if data_list else []
        return {"result_check_data": result_check_data}


if __name__ == "__main__":
    RedisProcessor().run()
