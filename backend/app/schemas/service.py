from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel


class ServiceBase(BaseModel):
    name: str
    owner: str
    sla_hours: float
    channels: List[str]
    aht_minutes: float
    effective_date: date


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    name: Optional[str] = None
    owner: Optional[str] = None
    sla_hours: Optional[float] = None
    channels: Optional[List[str]] = None
    aht_minutes: Optional[float] = None
    effective_date: Optional[date] = None


class ServiceResponse(ServiceBase):
    id: int
    version: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
