from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class ResourceCreate(BaseModel):
    department: str
    staff_count: int
    work_minutes_per_day: int = 480
    utilization_pct: float = 0.85


class ResourceUpdate(BaseModel):
    department: Optional[str] = None
    staff_count: Optional[int] = None
    work_minutes_per_day: Optional[int] = None
    utilization_pct: Optional[float] = None


class ResourceResponse(BaseModel):
    id: int
    department: str
    staff_count: int
    work_minutes_per_day: int
    utilization_pct: float
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CapacityResultResponse(BaseModel):
    id: int
    service_id: int
    resource_id: int
    period: str
    available_min: float
    required_min: float
    gap: float
    required_fte: float
    sla_risk: str
    scenario_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ScenarioCreate(BaseModel):
    name: str
    multiplier: float = 1.0
    description: Optional[str] = None


class ScenarioResponse(BaseModel):
    id: int
    name: str
    multiplier: float
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
