from decimal import Decimal

from yoraito_reporting.kpi import evaluate_formula, default_kpis, KPI, KPI_CATEGORIES


def test_basic_arithmetic():
    assert evaluate_formula("revenue - expenses", {"revenue": 100, "expenses": 40}) == Decimal("60")


def test_division():
    r = evaluate_formula("revenue / total_assets", {"revenue": 100, "total_assets": 200})
    assert r == Decimal("0.5")


def test_gross_margin():
    r = evaluate_formula("(revenue - cogs) / revenue * 100", {"revenue": 100, "cogs": 60})
    assert r == Decimal("40")


def test_unknown_metric():
    try:
        evaluate_formula("x + 1", {"y": 2})
    except KeyError:
        return
    assert False


def test_division_by_zero():
    try:
        evaluate_formula("a / b", {"a": 10, "b": 0})
    except ZeroDivisionError:
        return
    assert False


def test_empty_formula():
    try:
        evaluate_formula("", {"a": 1})
    except ValueError:
        return
    assert False


def test_default_kpis():
    ks = default_kpis()
    assert len(ks) >= 10
    codes = {k.code for k in ks}
    assert "revenue" in codes
    assert "gross_margin" in codes


def test_kpi_categories():
    assert "profitability" in KPI_CATEGORIES


def test_kpi_to_dict():
    k = KPI("r", "Revenue", "revenue")
    d = k.to_dict()
    assert d["code"] == "r"
    assert d["formula"] == "revenue"