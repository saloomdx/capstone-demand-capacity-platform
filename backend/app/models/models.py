from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    ForeignKey, JSON, Enum as SAEnum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.models.base import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    planner = "planner"
    viewer = "viewer"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), nullable=False, default=UserRole.viewer)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Service(Base):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    owner = Column(String(255), nullable=False)
    sla_hours = Column(Float, nullable=False)
    channels = Column(JSON, nullable=False, default=list)
    aht_minutes = Column(Float, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    effective_date = Column(Date, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    historical_demand = relationship("HistoricalDemand", back_populates="service")
    forecasts = relationship("Forecast", back_populates="service")
    capacity_results = relationship("CapacityResult", back_populates="service")


class HistoricalDemand(Base):
    __tablename__ = "historical_demand"

    id = Column(Integer, primary_key=True, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    period = Column(String(10), nullable=False)
    transaction_count = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    service = relationship("Service", back_populates="historical_demand")


class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    model = Column(String(100), nullable=False)
    period = Column(String(10), nullable=False)
    predicted_demand = Column(Float, nullable=False)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    mape = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    service = relationship("Service", back_populates="forecasts")


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    department = Column(String(255), nullable=False, index=True)
    staff_count = Column(Integer, nullable=False)
    work_minutes_per_day = Column(Integer, default=480, nullable=False)
    utilization_pct = Column(Float, default=0.85, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    capacity_results = relationship("CapacityResult", back_populates="resource")


class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    multiplier = Column(Float, nullable=False, default=1.0)
    description = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    capacity_results = relationship("CapacityResult", back_populates="scenario")


class CapacityResult(Base):
    __tablename__ = "capacity_results"

    id = Column(Integer, primary_key=True, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id"), nullable=False)
    period = Column(String(10), nullable=False)
    available_min = Column(Float, nullable=False)
    required_min = Column(Float, nullable=False)
    gap = Column(Float, nullable=False)
    required_fte = Column(Float, nullable=False)
    sla_risk = Column(String(50), nullable=False)
    scenario_id = Column(Integer, ForeignKey("scenarios.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    service = relationship("Service", back_populates="capacity_results")
    resource = relationship("Resource", back_populates="capacity_results")
    scenario = relationship("Scenario", back_populates="capacity_results")
