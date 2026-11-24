"""Variance engine: compute and persist variance analysis."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from yoraito_core.ledger import to_table
from yoraito_core.storage import SnapshotStore

from . import schemas  # noqa: F401
from .variance import variance_analysis, budget_vs_actuals


def compute_variances(kpi_id: str, period: str, actual: Decimal,
                      budget: Decimal | None = None,
                      prior_year: Decimal | None = None,
                      prior_period: Decimal | None = None,
                      forecast: Decimal | None = None,
                      explanation: str | None = None) -> dict[str, Any]:
    v = variance_analysis(actual, budget=budget, prior_year=prior_year,
                          prior_period=prior_period, forecast=forecast)
    return {
        "variance_id": f"{kpi_id}:{period}",
        "kpi_id": kpi_id,
        "period": period,
        "actual": actual,
        "budget": budget,
        "prior_year": prior_year,
        "forecast": forecast,
        "prior_period": prior_period,
        "variance_budget": v.get("variance_budget"),
        "variance_budget_pct": v.get("variance_budget_pct"),
        "variance_prior_year": v.get("variance_prior_year"),
        "variance_prior_year_pct": v.get("variance_prior_year_pct"),
        "explanation": explanation,
    }


def persist_variances(store: SnapshotStore, tenant_id: str, rows: list[dict[str, Any]]) -> None:
    prepared = []
    for r in rows:
        prepared.append({
            "tenant_id": tenant_id,
            "variance_id": r.get("variance_id", f"{r['kpi_id']}:{r['period']}"),
            "kpi_id": r["kpi_id"],
            "period": r["period"],
            "actual": r["actual"],
            "budget": r.get("budget"),
            "prior_year": r.get("prior_year"),
            "forecast": r.get("forecast"),
            "prior_period": r.get("prior_period"),
            "variance_budget": r.get("variance_budget"),
            "variance_budget_pct": r.get("variance_budget_pct"),
            "variance_prior_year": r.get("variance_prior_year"),
            "variance_prior_year_pct": r.get("variance_prior_year_pct"),
            "explanation": r.get("explanation"),
            "source_ref": r.get("source_ref", f"variance:{r['kpi_id']}:{r['period']}"),
        })
    from .ingest import ingest_variances
    ingest_variances(store, tenant_id, prepared)


def aggregate_budget_vs_actuals(actuals: dict[str, Any], budgets: dict[str, Any]) -> list[dict[str, Any]]:
    return budget_vs_actuals(actuals, budgets)