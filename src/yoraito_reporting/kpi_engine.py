"""KPI engine: evaluate KPI formulas against a values dict."""

from __future__ import annotations

from decimal import Decimal

from .kpi import default_kpis, evaluate_formula
from .variance import (variance, variance_pct, prior_period_variance,
                      prior_period_variance_pct, yoy_variance, yoy_variance_pct,
                      budget_vs_actuals, variance_analysis)


def compute_kpis(values: dict[str, object]) -> dict[str, Decimal | None]:
    result: dict[str, Decimal | None] = {}
    values = {"days": 365, **values}                    # the day-count KPIs (DSO, DPO, DIO) assume a year unless the caller says the figures cover fewer days
    for k in default_kpis():
        try:
            result[k.code] = evaluate_formula(k.formula, values)
        except (KeyError, ZeroDivisionError, ValueError):
            result[k.code] = None
    return result


def kpi_status(value: Decimal | None, kpi) -> str:
    if value is None:
        return "unknown"
    if kpi.threshold_green is not None and value >= kpi.threshold_green:
        return "green"
    if kpi.threshold_red is not None and value <= kpi.threshold_red:
        return "red"
    return "amber"