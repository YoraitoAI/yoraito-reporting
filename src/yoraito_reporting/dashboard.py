"""KPI dashboard data aggregation."""

from __future__ import annotations

from decimal import Decimal

from .kpi import default_kpis
from .kpi_engine import compute_kpis
from .variance import variance_analysis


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


def dashboard_with_variance(values: dict[str, object],
                           budget: dict[str, object] | None = None,
                           prior_year: dict[str, object] | None = None) -> list[dict]:
    computed = compute_kpis(values)
    out = []
    for k in default_kpis():
        v = computed.get(k.code)
        row = {
            "code": k.code,
            "name": k.name,
            "category": k.category,
            "unit": k.unit,
            "value": str(v),
        }
        if budget is not None and v is not None:
            b = budget.get(k.code)
            if b is not None:
                row["variance"] = variance_analysis(v, budget=Decimal(str(b)))
        if prior_year is not None and v is not None:
            p = prior_year.get(k.code)
            if p is not None:
                row["yoy"] = variance_analysis(v, prior_year=Decimal(str(p)))
        out.append(row)
    return out