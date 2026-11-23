from decimal import Decimal

from yoraito_reporting.money import (
    parse_amount,
    round_money,
    percentage_change,
    variance,
    variance_pct,
    margin,
    growth_rate,
    safe_divide,
)


def test_parse_amount_basic():
    assert parse_amount("1,234.56") == Decimal("1234.5600")
    assert parse_amount(None) == Decimal("0.0000")
    assert parse_amount("(100)") == Decimal("-100.0000")


def test_no_float():
    try:
        parse_amount(1.5)
    except ValueError:
        return
    # core refuses float
    assert False, "expected ValueError for float"


def test_round_money():
    assert round_money(Decimal("1.23456"), 2) == Decimal("1.23")


def test_percentage_change():
    r = percentage_change(Decimal("120"), Decimal("100"))
    assert r is not None
    assert r == Decimal("20")
    assert percentage_change(Decimal("100"), Decimal("0")) is None


def test_variance():
    assert variance(Decimal("120"), Decimal("100")) == Decimal("20.0000")


def test_variance_pct():
    assert variance_pct(Decimal("120"), Decimal("100")) is not None
    assert variance_pct(Decimal("100"), Decimal("0")) is None


def test_margin():
    assert margin(Decimal("40"), Decimal("100")) is not None
    assert margin(Decimal("40"), Decimal("0")) is None


def test_growth_rate():
    assert growth_rate(Decimal("110"), Decimal("100")) is not None


def test_safe_divide():
    assert safe_divide(Decimal("10"), Decimal("2")) == Decimal("5")
    assert safe_divide(Decimal("10"), Decimal("0")) is None