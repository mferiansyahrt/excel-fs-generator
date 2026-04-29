import json
import time

from loguru import logger
import redis

class RedisService:
    
    instance = None
    
    def __new__(cls):
        if cls.instance is None:
            cls.instance = redis.Redis(
                host='10.12.120.69',
                port=44415,
                password='r3dis4i2o23',
                db=7,
                decode_responses=True
            )
        return cls.instance

if __name__ == '__main__':
    redis_service = RedisService()
    num_keys = redis_service.dbsize()
    if num_keys == 0:
        print("Redis database is empty.")
    else:
        print(f"Redis database has {num_keys} keys.")