from typing import Dict, Any


class CapacityEngine:
    def compute(
        self,
        staff: int,
        work_minutes: int,
        utilization: float,
        forecast_demand: float,
        aht: float
    ) -> Dict[str, Any]:
        available_min = staff * work_minutes * utilization
        required_min = forecast_demand * aht
        gap = available_min - required_min
        if work_minutes > 0 and utilization > 0:
            required_fte = required_min / (work_minutes * utilization)
        else:
            required_fte = 0.0
        sla_risk = self._classify_risk(gap, available_min)
        return {
            "available_min": round(available_min, 2),
            "required_min": round(required_min, 2),
            "gap": round(gap, 2),
            "required_fte": round(required_fte, 2),
            "sla_risk": sla_risk
        }

    def _classify_risk(self, gap: float, available_min: float) -> str:
        if gap < 0:
            return "Overloaded"
        elif available_min > 0 and gap < available_min * 0.10:
            return "At Risk"
        else:
            return "OK"
