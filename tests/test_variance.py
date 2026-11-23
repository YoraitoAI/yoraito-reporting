from decimal import Decimal

from yoraito_reporting.variance import (
    variance, variance_pct, prior_period_variance, prior_period_variance_pct,
    yoy_variance, yoy_variance_pct, budget_vs_actuals, variance_analysis,
)


def test_variance():
    assert variance(Decimal("120"), Decimal("100")) == Decimal("20")


def test_variance_pct():
    assert variance_pct(Decimal("120"), Decimal("100")) is not None
    assert variance_pct(Decimal("100"), Decimal("0")) is None


def test_prior_period():
    assert prior_period_variance(Decimal("120"), Decimal("110")) == Decimal("10")
    assert prior_period_variance_pct(Decimal("120"), Decimal("100")) is not None


def test_yoy():
    assert yoy_variance(Decimal("120"), Decimal("90")) == Decimal("30")
    assert yoy_variance_pct(Decimal("120"), Decimal("100")) is not None


def test_budget_vs_actuals():
    rows = budget_vs_actuals({"a": 10, "b": 5}, {"a": 8, "b": 5})
    assert len(rows) == 2


def test_variance_analysis_full():
    r = variance_analysis(Decimal("100"), budget=Decimal("90"), prior_year=Decimal("80"),
                          prior_period=Decimal("95"), forecast=Decimal("105"))
    assert r["variance_budget"] == Decimal("10")
    assert r["variance_prior_year"] == Decimal("20")
    assert r["variance_prior_period"] == Decimal("5")
    assert r["variance_forecast"] == Decimal("-5")