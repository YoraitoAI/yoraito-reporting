from decimal import Decimal
from yoraito_reporting.rolling_forecast import rolling_forecast
from yoraito_reporting.assumptions import add_assumption, list_assumptions
from yoraito_reporting.adjustment_entries import add_adjustment, apply_adjustments
from yoraito_reporting.consolidated_budgets import consolidate_budgets


def test_rolling():
    r = rolling_forecast({"revenue": 100, "cogs": 40, "operating_expenses": 20}, periods=3)
    assert r["rolling"] is True
    assert len(r["pl"]) == 3


def test_assumptions():
    a = add_assumption("growth", "5% revenue growth")
    assert a["key"] == "growth"
    assert len(list_assumptions([a])) == 1


def test_adjustments():
    results = [{"line": "Revenue", "amount": 100}]
    adjs = [add_adjustment("Revenue", Decimal("10"), "correction")]
    r = apply_adjustments(results, adjs)
    assert r[0]["adjusted_amount"] == Decimal("110")


def test_consolidated_budgets():
    r = consolidate_budgets({"A": {"rev": 100}, "B": {"rev": 200}})
    assert r["consolidated"]["rev"] == Decimal("300")