from decimal import Decimal

from yoraito_reporting.kpi_engine import compute_kpis, variance, variance_analysis
from yoraito_reporting.dashboard import dashboard_data, dashboard_with_variance
from yoraito_reporting.variance import budget_vs_actuals


def test_compute_kpis():
    values = {"revenue": 100, "cogs": 60, "operating_expenses": 10,
              "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
              "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15}
    res = compute_kpis(values)
    assert res["revenue"] is not None
    assert res["gross_margin"] is not None


def test_dashboard_data():
    values = {"revenue": 100, "cogs": 60, "operating_expenses": 10,
              "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
              "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15}
    data = dashboard_data(values)
    assert len(data) >= 10
    assert any(d["code"] == "revenue" for d in data)


def test_variance_analysis():
    r = variance_analysis(Decimal("120"), budget=Decimal("100"), prior_year=Decimal("90"))
    assert r["variance_budget"] == Decimal("20")
    assert r["variance_budget_pct"] is not None
    bva = budget_vs_actuals({"rev": 120}, {"rev": 100})
    assert bva[0]["variance"] == Decimal("20")


def test_variance_imports():
    assert variance(Decimal("10"), Decimal("4")) == Decimal("6")


def test_dashboard_with_variance():
    values = {"revenue": 100, "cogs": 60, "operating_expenses": 10,
              "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
              "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15}
    data = dashboard_with_variance(values, budget={"revenue": 90}, prior_year={"revenue": 80})
    rev = next(d for d in data if d["code"] == "revenue")
    assert "variance" in rev
    assert "yoy" in rev