"""Reporting money helpers on top of yoraito_core.money.

All amounts are ``Decimal``. Never ``float``.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN

from yoraito_core.money import SCALE, parse_amount

__all__ = [
    "SCALE",
    "parse_amount",
    "round_money",
    "percentage_change",
    "variance",
    "variance_pct",
    "margin",
    "growth_rate",
    "safe_divide",
]


def round_money(amount: Decimal, places: int = 4) -> Decimal:
    q = Decimal(1).scaleb(-places)
    return amount.quantize(q, rounding=ROUND_HALF_EVEN)


def safe_divide(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator


def percentage_change(current: Decimal, prior: Decimal) -> Decimal | None:
    if prior == 0:
        return None
    return (current - prior) / prior * Decimal(100)


def variance(actual: Decimal, budget: Decimal) -> Decimal:
    return actual - budget


def variance_pct(actual: Decimal, budget: Decimal) -> Decimal | None:
    if budget == 0:
        return None
    return (actual - budget) / budget * Decimal(100)


def margin(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator * Decimal(100)


def growth_rate(current: Decimal, prior: Decimal) -> Decimal | None:
    return percentage_change(current, prior)