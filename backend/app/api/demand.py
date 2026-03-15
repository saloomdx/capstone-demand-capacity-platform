import io
import csv
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user, require_role
from app.models.models import HistoricalDemand, Service, User, UserRole
from app.schemas.demand import DemandRecord, DemandRecordResponse, DemandUploadResponse

router = APIRouter()


@router.post("/upload", response_model=DemandUploadResponse)
async def upload_demand_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")

    content = await file.read()
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"service_name", "period", "transaction_count"}
    # Also accept service_id instead of service_name
    headers = set(reader.fieldnames or [])
    if not (required_cols.issubset(headers) or {"service_id", "period", "transaction_count"}.issubset(headers)):
        raise HTTPException(
            status_code=400,
            detail=f"CSV must have columns: service_name (or service_id), period, transaction_count. Got: {list(headers)}"
        )

    records_created = 0
    records_updated = 0
    errors = []

    for i, row in enumerate(reader, start=2):
        try:
            # Resolve service
            if "service_id" in headers and row.get("service_id"):
                service = db.query(Service).filter(
                    Service.id == int(row["service_id"]),
                    Service.is_active == True
                ).first()
                if not service:
                    errors.append(f"Row {i}: service_id {row['service_id']} not found")
                    continue
            else:
                name = row.get("service_name", "").strip()
                if not name:
                    errors.append(f"Row {i}: service_name is empty")
                    continue
                service = db.query(Service).filter(
                    Service.name == name,
                    Service.is_active == True
                ).first()
                if not service:
                    errors.append(f"Row {i}: service '{name}' not found")
                    continue

            period = row.get("period", "").strip()
            if not period:
                errors.append(f"Row {i}: period is empty")
                continue

            try:
                tx_count = int(row["transaction_count"])
            except (ValueError, KeyError):
                errors.append(f"Row {i}: invalid transaction_count '{row.get('transaction_count')}'")
                continue

            # Upsert
            existing = db.query(HistoricalDemand).filter(
                HistoricalDemand.service_id == service.id,
                HistoricalDemand.period == period
            ).first()

            if existing:
                existing.transaction_count = tx_count
                records_updated += 1
            else:
                record = HistoricalDemand(
                    service_id=service.id,
                    period=period,
                    transaction_count=tx_count
                )
                db.add(record)
                records_created += 1

        except Exception as e:
            errors.append(f"Row {i}: unexpected error - {str(e)}")

    db.commit()
    return DemandUploadResponse(
        records_created=records_created,
        records_updated=records_updated,
        errors=errors
    )


@router.get("/", response_model=List[DemandRecordResponse])
def list_demand(
    service_id: Optional[int] = Query(None),
    period_from: Optional[str] = Query(None),
    period_to: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(HistoricalDemand)
    if service_id:
        query = query.filter(HistoricalDemand.service_id == service_id)
    if period_from:
        query = query.filter(HistoricalDemand.period >= period_from)
    if period_to:
        query = query.filter(HistoricalDemand.period <= period_to)
    return query.order_by(HistoricalDemand.service_id, HistoricalDemand.period).all()


@router.get("/services/{service_id}", response_model=List[DemandRecordResponse])
def get_service_demand(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    records = db.query(HistoricalDemand).filter(
        HistoricalDemand.service_id == service_id
    ).order_by(HistoricalDemand.period).all()
    return records


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_demand_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin]))
):
    record = db.query(HistoricalDemand).filter(HistoricalDemand.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(record)
    db.commit()
