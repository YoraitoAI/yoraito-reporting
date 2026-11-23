"""Variance analysis: actual vs budget, prior period, YoY."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from .money import variance as _variance, variance_pct as _variance_pct, percentage_change


def variance(actual: Decimal, budget: Decimal) -> Decimal:
    return _variance(actual, budget)


def variance_pct(actual: Decimal, budget: Decimal) -> Decimal | None:
    return _variance_pct(actual, budget)


def prior_period_variance(actual: Decimal, prior: Decimal) -> Decimal:
    return actual - prior


def prior_period_variance_pct(actual: Decimal, prior: Decimal) -> Decimal | None:
    return percentage_change(actual, prior)


def yoy_variance(actual: Decimal, prior_year: Decimal) -> Decimal:
    return actual - prior_year


def yoy_variance_pct(actual: Decimal, prior_year: Decimal) -> Decimal | None:
    return percentage_change(actual, prior_year)


def budget_vs_actuals(actuals: dict[str, Any], budgets: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare actuals to budgets per key. Returns list of variance rows."""
    rows = []
    keys = set(actuals) | set(budgets)
    for key in sorted(keys):
        a = Decimal(str(actuals.get(key, 0)))
        b = Decimal(str(budgets.get(key, 0)))
        rows.append({
            "key": key,
            "actual": a,
            "budget": b,
            "variance": a - b,
            "variance_pct": variance_pct(a, b),
        })
    return rows


def variance_analysis(actual: Decimal, budget: Decimal | None = None,
                      prior_year: Decimal | None = None,
                      prior_period: Decimal | None = None,
                      forecast: Decimal | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"actual": actual}
    if budget is not None:
        result["budget"] = budget
        result["variance_budget"] = actual - budget
        result["variance_budget_pct"] = variance_pct(actual, budget)
    if prior_year is not None:
        result["prior_year"] = prior_year
        result["variance_prior_year"] = actual - prior_year
        result["variance_prior_year_pct"] = percentage_change(actual, prior_year)
    if prior_period is not None:
        result["prior_period"] = prior_period
        result["variance_prior_period"] = actual - prior_period
        result["variance_prior_period_pct"] = percentage_change(actual, prior_period)
    if forecast is not None:
        result["forecast"] = forecast
        result["variance_forecast"] = actual - forecast
    return result