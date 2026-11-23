"""KPI dashboard data aggregation."""

from __future__ import annotations

from .kpi import default_kpis
from .kpi_engine import compute_kpis


def dashboard_data(values: dict[str, object]) -> list[dict]:
    computed = compute_kpis(values)
    out = []
    for k in default_kpis():
        out.append({
            "code": k.code,
            "name": k.name,
            "category": k.category,
            "unit": k.unit,
            "value": str(computed.get(k.code)),
        })
    return out