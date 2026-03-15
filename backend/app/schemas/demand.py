from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel


class DemandRecord(BaseModel):
    service_id: int
    period: str
    transaction_count: int


class DemandRecordResponse(BaseModel):
    id: int
    service_id: int
    period: str
    transaction_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class DemandUploadResponse(BaseModel):
    records_created: int
    records_updated: int
    errors: List[str]
