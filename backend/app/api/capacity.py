from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user, require_role
from app.models.models import (
    Resource, CapacityResult, Scenario, Service, Forecast, User, UserRole
)
from app.schemas.capacity import (
    ResourceCreate, ResourceUpdate, ResourceResponse,
    CapacityResultResponse, ScenarioCreate, ScenarioResponse
)
from app.services.capacity import CapacityEngine

router = APIRouter()
engine = CapacityEngine()


# ─── Resources ───────────────────────────────────────────────────────────────

@router.post("/resources", response_model=ResourceResponse, status_code=status.HTTP_201_CREATED)
def create_resource(
    data: ResourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    existing = db.query(Resource).filter(Resource.department == data.department).first()
    if existing:
        # Update instead
        existing.staff_count = data.staff_count
        existing.work_minutes_per_day = data.work_minutes_per_day
        existing.utilization_pct = data.utilization_pct
        db.commit()
        db.refresh(existing)
        return existing
    resource = Resource(
        department=data.department,
        staff_count=data.staff_count,
        work_minutes_per_day=data.work_minutes_per_day,
        utilization_pct=data.utilization_pct
    )
    db.add(resource)
    db.commit()
    db.refresh(resource)
    return resource


@router.get("/resources", response_model=List[ResourceResponse])
def list_resources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Resource).all()


@router.put("/resources/{resource_id}", response_model=ResourceResponse)
def update_resource(
    resource_id: int,
    data: ResourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if data.department is not None:
        resource.department = data.department
    if data.staff_count is not None:
        resource.staff_count = data.staff_count
    if data.work_minutes_per_day is not None:
        resource.work_minutes_per_day = data.work_minutes_per_day
    if data.utilization_pct is not None:
        resource.utilization_pct = data.utilization_pct
    db.commit()
    db.refresh(resource)
    return resource


# ─── Scenarios ───────────────────────────────────────────────────────────────

@router.post("/scenarios", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
def create_scenario(
    data: ScenarioCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    scenario = Scenario(name=data.name, multiplier=data.multiplier, description=data.description)
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


@router.get("/scenarios", response_model=List[ScenarioResponse])
def list_scenarios(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Scenario).all()


# ─── Compute ─────────────────────────────────────────────────────────────────

@router.post("/compute/{service_id}")
def compute_capacity(
    service_id: int,
    scenario_multiplier: float = Query(default=1.0, ge=0.1, le=10.0),
    scenario_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Get the owning department's resource config
    resource = db.query(Resource).filter(
        Resource.department == service.owner
    ).first()
    if not resource:
        # Try any resource as fallback
        resource = db.query(Resource).first()
    if not resource:
        raise HTTPException(
            status_code=400,
            detail=f"No resource configuration found for department '{service.owner}'. Please create one first."
        )

    # Get latest forecasts grouped by period
    forecasts = db.query(Forecast).filter(
        Forecast.service_id == service_id
    ).order_by(Forecast.period, Forecast.mape).all()

    if not forecasts:
        raise HTTPException(
            status_code=400,
            detail="No forecast data available. Run forecasting first."
        )

    # Take best forecast per period (lowest mape)
    period_best: Dict[str, float] = {}
    for f in forecasts:
        if f.period not in period_best:
            period_best[f.period] = f.predicted_demand

    # Delete existing capacity results for this service + scenario
    delete_q = db.query(CapacityResult).filter(
        CapacityResult.service_id == service_id
    )
    if scenario_id:
        delete_q = delete_q.filter(CapacityResult.scenario_id == scenario_id)
    delete_q.delete()

    results = []
    for period, demand in period_best.items():
        adjusted_demand = demand * scenario_multiplier
        computed = engine.compute(
            staff=resource.staff_count,
            work_minutes=resource.work_minutes_per_day,
            utilization=resource.utilization_pct,
            forecast_demand=adjusted_demand,
            aht=service.aht_minutes
        )
        cap_result = CapacityResult(
            service_id=service_id,
            resource_id=resource.id,
            period=period,
            available_min=computed["available_min"],
            required_min=computed["required_min"],
            gap=computed["gap"],
            required_fte=computed["required_fte"],
            sla_risk=computed["sla_risk"],
            scenario_id=scenario_id
        )
        db.add(cap_result)
        results.append({
            "period": period,
            "forecast_demand": round(adjusted_demand, 2),
            **computed
        })

    db.commit()
    return {
        "service_id": service_id,
        "service_name": service.name,
        "department": service.owner,
        "aht_minutes": service.aht_minutes,
        "resource": {
            "id": resource.id,
            "department": resource.department,
            "staff_count": resource.staff_count,
            "work_minutes_per_day": resource.work_minutes_per_day,
            "utilization_pct": resource.utilization_pct
        },
        "scenario_multiplier": scenario_multiplier,
        "results": results
    }


@router.get("/results", response_model=List[CapacityResultResponse])
def list_capacity_results(
    service_id: Optional[int] = Query(None),
    period: Optional[str] = Query(None),
    risk: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(CapacityResult)
    if service_id:
        query = query.filter(CapacityResult.service_id == service_id)
    if period:
        query = query.filter(CapacityResult.period == period)
    if risk:
        query = query.filter(CapacityResult.sla_risk == risk)
    return query.order_by(CapacityResult.service_id, CapacityResult.period).all()


@router.get("/compute/scenario/{service_id}")
def compute_scenario_comparison(
    service_id: int,
    custom_growth: float = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    resource = db.query(Resource).filter(Resource.department == service.owner).first()
    if not resource:
        resource = db.query(Resource).first()
    if not resource:
        raise HTTPException(status_code=400, detail="No resource config found")

    forecasts = db.query(Forecast).filter(
        Forecast.service_id == service_id
    ).order_by(Forecast.period, Forecast.mape).all()

    if not forecasts:
        raise HTTPException(status_code=400, detail="No forecast data. Run forecasting first.")

    period_best: Dict[str, float] = {}
    for f in forecasts:
        if f.period not in period_best:
            period_best[f.period] = f.predicted_demand

    scenarios_def = [
        {"name": "Baseline", "multiplier": 1.0},
        {"name": "Peak Season", "multiplier": 1.2},
        {"name": "Annual Growth", "multiplier": 1.15},
    ]
    if custom_growth is not None:
        scenarios_def.append({"name": f"Custom ({custom_growth}x)", "multiplier": custom_growth})

    all_scenarios = {}
    for sc in scenarios_def:
        sc_results = []
        for period, demand in period_best.items():
            adjusted = demand * sc["multiplier"]
            computed = engine.compute(
                staff=resource.staff_count,
                work_minutes=resource.work_minutes_per_day,
                utilization=resource.utilization_pct,
                forecast_demand=adjusted,
                aht=service.aht_minutes
            )
            sc_results.append({"period": period, "forecast_demand": round(adjusted, 2), **computed})
        all_scenarios[sc["name"]] = {"multiplier": sc["multiplier"], "results": sc_results}

    return {
        "service_id": service_id,
        "service_name": service.name,
        "scenarios": all_scenarios
    }
