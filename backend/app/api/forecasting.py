import io
import csv
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd

from app.core.database import get_db
from app.api.auth import get_current_user, require_role
from app.models.models import HistoricalDemand, Forecast, Service, User, UserRole
from app.services.forecasting import ForecastingEngine

router = APIRouter()


@router.post("/run/{service_id}")
def run_forecast(
    service_id: int,
    forecast_periods: int = Query(default=6, ge=1, le=24),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin, UserRole.planner]))
):
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.is_active == True
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    records = db.query(HistoricalDemand).filter(
        HistoricalDemand.service_id == service_id
    ).order_by(HistoricalDemand.period).all()

    if len(records) < 3:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough historical data. Need at least 3 records, found {len(records)}"
        )

    df = pd.DataFrame([{"period": r.period, "transaction_count": r.transaction_count} for r in records])
    engine = ForecastingEngine(df)
    results = engine.run_all(forecast_periods=forecast_periods)

    # Delete old forecasts for this service
    db.query(Forecast).filter(Forecast.service_id == service_id).delete()

    # Store new forecasts
    model_names = ["moving_average", "exponential_smoothing", "sarima"]
    for model_name in model_names:
        res = results.get(model_name, {})
        if "error" in res:
            continue
        predictions = res.get("predictions", [])
        periods = res.get("periods", [])
        mae = res.get("mae")
        rmse = res.get("rmse")
        mape = res.get("mape")
        for period, pred in zip(periods, predictions):
            forecast_record = Forecast(
                service_id=service_id,
                model=model_name,
                period=period,
                predicted_demand=pred,
                mae=mae,
                rmse=rmse,
                mape=mape
            )
            db.add(forecast_record)

    db.commit()
    return results


@router.get("/results/{service_id}")
def get_forecast_results(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    forecasts = db.query(Forecast).filter(
        Forecast.service_id == service_id
    ).order_by(Forecast.model, Forecast.period).all()

    result: Dict[str, Any] = {}
    for f in forecasts:
        if f.model not in result:
            result[f.model] = {
                "model": f.model,
                "mae": f.mae,
                "rmse": f.rmse,
                "mape": f.mape,
                "predictions": [],
                "periods": []
            }
        result[f.model]["predictions"].append(f.predicted_demand)
        result[f.model]["periods"].append(f.period)

    return {"service_id": service_id, "service_name": service.name, "models": list(result.values())}


@router.get("/chart/{service_id}")
def get_forecast_chart(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Historical data
    hist_records = db.query(HistoricalDemand).filter(
        HistoricalDemand.service_id == service_id
    ).order_by(HistoricalDemand.period).all()

    hist_periods = [r.period for r in hist_records]
    hist_values = [r.transaction_count for r in hist_records]

    # Forecast data
    forecasts = db.query(Forecast).filter(
        Forecast.service_id == service_id
    ).order_by(Forecast.model, Forecast.period).all()

    model_data: Dict[str, Any] = {}
    for f in forecasts:
        if f.model not in model_data:
            model_data[f.model] = {"periods": [], "values": []}
        model_data[f.model]["periods"].append(f.period)
        model_data[f.model]["values"].append(f.predicted_demand)

    colors = {
        "moving_average": "#636EFA",
        "exponential_smoothing": "#EF553B",
        "sarima": "#00CC96"
    }

    traces = [
        {
            "x": hist_periods,
            "y": hist_values,
            "type": "scatter",
            "mode": "lines+markers",
            "name": "Historical",
            "line": {"color": "#888888", "width": 2},
            "marker": {"size": 5}
        }
    ]

    for model_name, data in model_data.items():
        traces.append({
            "x": data["periods"],
            "y": data["values"],
            "type": "scatter",
            "mode": "lines+markers",
            "name": model_name.replace("_", " ").title(),
            "line": {"color": colors.get(model_name, "#000000"), "dash": "dash", "width": 2},
            "marker": {"size": 6}
        })

    layout = {
        "title": f"Demand Forecast — {service.name}",
        "xaxis": {"title": "Period"},
        "yaxis": {"title": "Transaction Count"},
        "legend": {"x": 0, "y": 1},
        "hovermode": "x unified",
        "plot_bgcolor": "#ffffff",
        "paper_bgcolor": "#ffffff"
    }

    return {"data": traces, "layout": layout}


@router.get("/download/{service_id}")
def download_forecast_csv(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    forecasts = db.query(Forecast).filter(
        Forecast.service_id == service_id
    ).order_by(Forecast.model, Forecast.period).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["service_id", "service_name", "model", "period", "predicted_demand", "mae", "rmse", "mape"])
    for f in forecasts:
        writer.writerow([f.service_id, service.name, f.model, f.period, f.predicted_demand, f.mae, f.rmse, f.mape])

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=forecast_{service_id}.csv"}
    )
