from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user, require_role
from app.models.models import Service, User, UserRole
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceResponse

router = APIRouter()


@router.get("/", response_model=List[ServiceResponse])
def list_services(
    owner: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
    sla_tier: Optional[float] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Service).filter(Service.is_active == True)
    if owner:
        query = query.filter(Service.owner.ilike(f"%{owner}%"))
    if sla_tier is not None:
        query = query.filter(Service.sla_hours <= sla_tier)
    services = query.all()
    if channel:
        services = [s for s in services if channel in (s.channels or [])]
    return services


@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    data: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    service = Service(
        name=data.name,
        owner=data.owner,
        sla_hours=data.sla_hours,
        channels=data.channels,
        aht_minutes=data.aht_minutes,
        effective_date=data.effective_date,
        version=1,
        is_active=True
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.get("/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


@router.put("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    data: ServiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    old_service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not old_service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Deactivate old version
    old_service.is_active = False
    db.flush()

    # Create new version with updated fields
    new_service = Service(
        name=data.name if data.name is not None else old_service.name,
        owner=data.owner if data.owner is not None else old_service.owner,
        sla_hours=data.sla_hours if data.sla_hours is not None else old_service.sla_hours,
        channels=data.channels if data.channels is not None else old_service.channels,
        aht_minutes=data.aht_minutes if data.aht_minutes is not None else old_service.aht_minutes,
        effective_date=data.effective_date if data.effective_date is not None else old_service.effective_date,
        version=old_service.version + 1,
        is_active=True
    )
    db.add(new_service)
    db.commit()
    db.refresh(new_service)
    return new_service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin]))
):
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    service.is_active = False
    db.commit()


@router.get("/{service_name}/history", response_model=List[ServiceResponse])
def get_service_history(
    service_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    services = db.query(Service).filter(
        Service.name == service_name
    ).order_by(Service.version.asc()).all()
    if not services:
        raise HTTPException(status_code=404, detail="No service history found")
    return services
