"""Non-financial KPI support: employee, operational, customer data."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def register_non_financial_kpi(kpi_registry, code: str, name: str, formula: str,
                               unit: str = "", target=None, glossary: str = ""):
    from yoraito_reporting.kpi import KPI, register_kpi
    k = KPI(code=code, name=name, formula=formula, category="operational",
            unit=unit, target=target, glossary=glossary)
    register_kpi(k)
    return k


def compute_non_financial(values: dict[str, Any]) -> dict[str, Any]:
    # Just pass through; non-financial KPIs are computed like any other
    return values