from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import (
    Service, CapacityResult, Resource, HistoricalDemand, Forecast, User
)
from app.services.capacity import CapacityEngine

router = APIRouter()
cap_engine = CapacityEngine()


@router.get("/summary")
def get_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    services = db.query(Service).filter(Service.is_active == True).all()
    total_services = len(services)

    # Get latest capacity results per service
    subq = db.query(
        CapacityResult.service_id,
        func.max(CapacityResult.period).label("max_period")
    ).group_by(CapacityResult.service_id).subquery()

    latest_results = db.query(CapacityResult).join(
        subq,
        (CapacityResult.service_id == subq.c.service_id) &
        (CapacityResult.period == subq.c.max_period)
    ).all()

    overloaded = [r for r in latest_results if r.sla_risk == "Overloaded"]
    at_risk = [r for r in latest_results if r.sla_risk == "At Risk"]
    ok = [r for r in latest_results if r.sla_risk == "OK"]

    # Ranked list of services by gap (most negative = worst first)
    ranked = []
    for r in sorted(latest_results, key=lambda x: x.gap):
        svc = db.query(Service).filter(Service.id == r.service_id).first()
        ranked.append({
            "service_id": r.service_id,
            "service_name": svc.name if svc else "Unknown",
            "period": r.period,
            "gap": r.gap,
            "available_min": r.available_min,
            "required_min": r.required_min,
            "required_fte": r.required_fte,
            "sla_risk": r.sla_risk
        })

    return {
        "total_services": total_services,
        "overloaded_count": len(overloaded),
        "at_risk_count": len(at_risk),
        "ok_count": len(ok),
        "services_with_results": len(latest_results),
        "ranked_services": ranked
    }


@router.get("/recommendations")
def get_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    recommendations = []

    services = db.query(Service).filter(Service.is_active == True).all()

    # Get mean AHT
    mean_aht = sum(s.aht_minutes for s in services) / len(services) if services else 0

    # Latest capacity results
    subq = db.query(
        CapacityResult.service_id,
        func.max(CapacityResult.period).label("max_period")
    ).group_by(CapacityResult.service_id).subquery()

    latest_results = db.query(CapacityResult).join(
        subq,
        (CapacityResult.service_id == subq.c.service_id) &
        (CapacityResult.period == subq.c.max_period)
    ).all()

    for r in latest_results:
        svc = db.query(Service).filter(Service.id == r.service_id).first()
        if not svc:
            continue
        if r.gap < 0:
            recommendations.append({
                "type": "staffing",
                "severity": "critical",
                "service_id": r.service_id,
                "service_name": svc.name,
                "message": f"Reallocate staff or hire additional FTEs for {svc.name}. "
                           f"Capacity gap: {abs(r.gap):.0f} min/day ({r.required_fte:.1f} FTEs required)"
            })
        if mean_aht > 0 and svc.aht_minutes > mean_aht * 1.5:
            pct_above = ((svc.aht_minutes - mean_aht) / mean_aht * 100)
            recommendations.append({
                "type": "process",
                "severity": "warning",
                "service_id": svc.id,
                "service_name": svc.name,
                "message": f"Investigate process improvement for {svc.name} — "
                           f"AHT is {pct_above:.1f}% above average ({svc.aht_minutes:.1f} min vs {mean_aht:.1f} min avg)"
            })

    # Resource utilization warnings
    resources = db.query(Resource).all()
    for res in resources:
        if res.utilization_pct > 0.90:
            recommendations.append({
                "type": "burnout",
                "severity": "warning",
                "service_id": None,
                "service_name": None,
                "department": res.department,
                "message": f"Burnout risk in {res.department} — utilization at {res.utilization_pct * 100:.1f}%"
            })

    return {"recommendations": recommendations, "total": len(recommendations)}


@router.get("/scenarios")
def compare_scenarios(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    services = db.query(Service).filter(Service.is_active == True).all()
    resources = {r.department: r for r in db.query(Resource).all()}

    scenario_multipliers = [
        {"name": "Baseline", "multiplier": 1.0},
        {"name": "Peak Season", "multiplier": 1.2},
        {"name": "Annual Growth", "multiplier": 1.15},
    ]

    results = []
    for svc in services:
        resource = resources.get(svc.owner) or db.query(Resource).first()
        if not resource:
            continue

        forecasts = db.query(Forecast).filter(
            Forecast.service_id == svc.id
        ).order_by(Forecast.period, Forecast.mape).all()

        period_best: Dict[str, float] = {}
        for f in forecasts:
            if f.period not in period_best:
                period_best[f.period] = f.predicted_demand

        if not period_best:
            continue

        avg_demand = sum(period_best.values()) / len(period_best)

        svc_scenarios = {}
        for sc in scenario_multipliers:
            adjusted = avg_demand * sc["multiplier"]
            computed = cap_engine.compute(
                staff=resource.staff_count,
                work_minutes=resource.work_minutes_per_day,
                utilization=resource.utilization_pct,
                forecast_demand=adjusted,
                aht=svc.aht_minutes
            )
            svc_scenarios[sc["name"]] = computed

        results.append({
            "service_id": svc.id,
            "service_name": svc.name,
            "scenarios": svc_scenarios
        })

    return {"scenario_comparison": results}


@router.get("/heatmap")
def get_heatmap(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Services × periods, color = gap
    services = db.query(Service).filter(Service.is_active == True).all()
    service_names = [s.name for s in services]
    service_map = {s.id: s.name for s in services}

    results = db.query(CapacityResult).all()

    periods = sorted(set(r.period for r in results))
    if not periods:
        return {"data": [], "layout": {"title": "Capacity Gap Heatmap"}}

    # Build z matrix: rows = services, cols = periods
    z = []
    for svc in services:
        row = []
        for period in periods:
            res = next((r for r in results if r.service_id == svc.id and r.period == period), None)
            row.append(round(res.gap, 2) if res else None)
        z.append(row)

    trace = {
        "type": "heatmap",
        "x": periods,
        "y": service_names,
        "z": z,
        "colorscale": [
            [0.0, "#d62728"],
            [0.5, "#ffdd57"],
            [1.0, "#2ca02c"]
        ],
        "colorbar": {"title": "Gap (min)"},
        "hoverongaps": False,
        "hovertemplate": "Period: %{x}<br>Service: %{y}<br>Gap: %{z:.0f} min<extra></extra>"
    }

    layout = {
        "title": "Capacity Gap Heatmap (Services × Periods)",
        "xaxis": {"title": "Period"},
        "yaxis": {"title": "Service", "automargin": True},
        "plot_bgcolor": "#ffffff",
        "paper_bgcolor": "#ffffff",
        "height": max(300, len(service_names) * 40 + 100)
    }

    return {"data": [trace], "layout": layout}


@router.get("/charts/waterfall/{service_id}")
def get_waterfall_chart(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    results = db.query(CapacityResult).filter(
        CapacityResult.service_id == service_id
    ).order_by(CapacityResult.period).all()

    if not results:
        raise HTTPException(status_code=404, detail="No capacity results for this service")

    latest = results[-1]

    measures = ["absolute", "absolute", "relative", "total"]
    x_labels = ["Available Capacity", "Required Capacity", "Gap", "Net Position"]
    y_values = [
        latest.available_min,
        -latest.required_min,
        latest.gap,
        latest.gap
    ]
    text_values = [
        f"{latest.available_min:.0f} min",
        f"{latest.required_min:.0f} min",
        f"{latest.gap:.0f} min",
        latest.sla_risk
    ]

    trace = {
        "type": "waterfall",
        "x": x_labels,
        "y": y_values,
        "measure": measures,
        "text": text_values,
        "textposition": "outside",
        "connector": {"line": {"color": "rgb(63, 63, 63)"}},
        "decreasing": {"marker": {"color": "#d62728"}},
        "increasing": {"marker": {"color": "#2ca02c"}},
        "totals": {"marker": {"color": "#636EFA"}}
    }

    layout = {
        "title": f"Capacity Waterfall — {service.name} ({latest.period})",
        "xaxis": {"title": "Component"},
        "yaxis": {"title": "Minutes"},
        "plot_bgcolor": "#ffffff",
        "paper_bgcolor": "#ffffff",
        "showlegend": False
    }

    return {"data": [trace], "layout": layout}
