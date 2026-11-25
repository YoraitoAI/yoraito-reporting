"""Revenue variance split into *volume* and *exchange rate*.

When revenue is earned in a foreign currency, "we are 500k above budget" can mean two very different things: you sold
more, or the currency moved in your favour. This module separates them:

    total variance  = actual_base - budget_base
    volume variance = (actual_foreign - budget_foreign) * budget_rate     <- what you sold, at the planned rate
    fx variance     = actual_foreign * (actual_rate - budget_rate)        <- what the rate did to what you actually sold

and ``volume + fx == total`` always (it is an identity, and the tests check it). Ported from reedai's revenue engine,
made currency-neutral. All ``Decimal``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from .budget import q2, to_decimal


@dataclass(frozen=True)
class FxLine:
    name: str
    budget_foreign: Decimal
    actual_foreign: Decimal
    budget_rate: Decimal
    actual_rate: Decimal

    @property
    def budget_base(self) -> Decimal:
        return self.budget_foreign * self.budget_rate

    @property
    def actual_base(self) -> Decimal:
        return self.actual_foreign * self.actual_rate

    @property
    def total_variance(self) -> Decimal:
        return self.actual_base - self.budget_base

    @property
    def volume_variance(self) -> Decimal:
        return (self.actual_foreign - self.budget_foreign) * self.budget_rate

    @property
    def fx_variance(self) -> Decimal:
        return self.actual_foreign * (self.actual_rate - self.budget_rate)

    def row(self) -> dict:
        return {"name": self.name, "budget_foreign": q2(self.budget_foreign), "actual_foreign": q2(self.actual_foreign),
                "budget_rate": self.budget_rate, "actual_rate": self.actual_rate,
                "budget_base": q2(self.budget_base), "actual_base": q2(self.actual_base),
                "total_variance": q2(self.total_variance), "volume_variance": q2(self.volume_variance),
                "fx_variance": q2(self.fx_variance)}


def make_line(raw: dict, default_budget_rate: Decimal | None = None) -> FxLine:
    """Build a line from ``{"name", "budget_foreign", "actual_foreign", "budget_rate"?, "actual_rate"?}``.

    A missing actual rate means "no movement" (the budget rate); a missing budget rate falls back to ``default_budget_rate``.
    A rate must be positive: a zero or negative rate is always a data error, so it is refused rather than computed.
    """
    name = raw.get("name", "")
    budget_rate = to_decimal(raw.get("budget_rate") if raw.get("budget_rate") not in (None, "") else default_budget_rate, "budget rate")
    actual_rate = to_decimal(raw.get("actual_rate") if raw.get("actual_rate") not in (None, "") else budget_rate, "actual rate")
    if budget_rate <= 0 or actual_rate <= 0:
        raise ValueError(f"line {name!r}: exchange rates must be greater than zero (budget {budget_rate}, actual {actual_rate})")
    return FxLine(name, to_decimal(raw.get("budget_foreign"), "budget"), to_decimal(raw.get("actual_foreign"), "actual"),
                  budget_rate, actual_rate)


def fx_decomposition(raw_lines: Iterable[dict], default_budget_rate: Decimal | None = None) -> dict:
    """Per-line and total split of revenue variance into volume and exchange-rate effects."""
    lines = [make_line(r, default_budget_rate) for r in raw_lines]
    total = {
        "budget_base": q2(sum((l.budget_base for l in lines), Decimal(0))),
        "actual_base": q2(sum((l.actual_base for l in lines), Decimal(0))),
        "total_variance": q2(sum((l.total_variance for l in lines), Decimal(0))),
        "volume_variance": q2(sum((l.volume_variance for l in lines), Decimal(0))),
        "fx_variance": q2(sum((l.fx_variance for l in lines), Decimal(0))),
    }
    # how much of the movement is the exchange rate rather than volume (the two can offset, so look at both magnitudes)
    movement = abs(total["fx_variance"]) + abs(total["volume_variance"])
    total["fx_share_pct"] = q2(abs(total["fx_variance"]) / movement * 100) if movement else Decimal(0)
    return {"lines": [l.row() for l in lines], "total": total}
