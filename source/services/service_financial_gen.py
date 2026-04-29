"""FastAPI service for Financial Model Generator.

Run with:
    uvicorn services.service_financial_gen:app --host 0.0.0.0 --port 8000
"""
import os
import sys
import traceback
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from loguru import logger

# Make sibling packages importable when uvicorn loads this module.
_path_this = os.path.dirname(os.path.abspath(__file__))
_path_source = os.path.dirname(_path_this)
if _path_source not in sys.path:
    sys.path.insert(0, _path_source)

from main_processor import RedisProcessor

processor = RedisProcessor()

app = FastAPI(
    title="Financial FS Excel Modelling Generator Service",
    description="Financial FS Excel Modelling Generator Service",
    version="0.1.0",
)


class RequestFinancialModelInput(BaseModel):
    context_path: Optional[str] = Field(default=None, example="")
    context_content: Optional[str] = Field(default=None, example="")
    model_name: Optional[str] = Field(default=None, example="MBG")
    auto_validate: bool = Field(default=True, example=True)
    province: Optional[str] = Field(default=None, example="Jawa Barat")
    city: Optional[str] = Field(default=None, example="Kabupaten Bandung")
    district: Optional[str] = Field(default=None, example="Kecamatan Ciwidey")
    subdistrict: Optional[str] = Field(default=None, example="Kelurahan Panundaan")
    use_dummy: Optional[bool] = Field(default=False, example=False)

    provider_sdk: Optional[Literal["claude", "openai"]] = Field(
        default=None, example="claude",
        description="Override backend SDK; falls back to env PROVIDER_SDK if None",
    )

    prod: bool = Field(default=True)
    log_id: Optional[str] = Field(default="")
    log_index: Optional[str] = Field(default="")
    tags: List[str] = Field(default=["financial_model_gen"])


@app.post("/request_financial_model")
async def request_financial_model(req: RequestFinancialModelInput) -> Dict[str, Any]:
    """Queue a financial model generation request via Redis."""
    logger.debug(f"Incoming payload → {req.model_dump(mode='json')}")
    try:
        data: Dict[str, Any] = req.dict()
        data["status"] = "pending"
        return processor.request(data)
    except Exception:
        logger.error(traceback.format_exc())
        raise HTTPException(500, "Failed to enqueue financial-model job")


class FinancialGenCheckStatus(BaseModel):
    job_id: Optional[str] = Field(default="")
    model_name: Optional[str] = Field(default="")


@app.post("/check_status")
def check_status(req: FinancialGenCheckStatus):
    logger.debug(f"Incoming payload → {req.model_dump(mode='json')}")
    try:
        result = processor.check_status(model_name=req.model_name, job_id=req.job_id)
        return {"detail": result}
    except Exception:
        logger.error(traceback.format_exc())
        raise HTTPException(500, "Failed to check job status")


class FinancialGenCheckData(BaseModel):
    job_id: Optional[str] = Field(default="")
    model_name: Optional[str] = Field(default="")


@app.post("/check_data")
def check_data(req: FinancialGenCheckData):
    logger.debug(f"Incoming payload → {req.model_dump(mode='json')}")
    try:
        return processor.check_data(model_name=req.model_name, job_id=req.job_id)
    except Exception:
        logger.error(traceback.format_exc())
        raise HTTPException(500, "Failed to fetch job data")
