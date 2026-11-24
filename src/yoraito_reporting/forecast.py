"""Basic forecasting: linear trend extrapolation (no ML)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def linear_forecast(values: list[Decimal], periods: int = 3) -> list[Decimal]:
    """Extrapolate using simple linear trend (average change)."""
    if len(values) < 2:
        return [values[-1] if values else Decimal(0)] * periods
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    avg_change = sum(changes, Decimal(0)) / Decimal(len(changes))
    last = values[-1]
    out = []
    for i in range(1, periods + 1):
        out.append(last + avg_change * i)
    return out


def forecast_series(data: list[dict[str, Any]], periods: int = 3) -> list[dict[str, Any]]:
    values = [Decimal(str(d.get("value", 0))) for d in data]
    fc = linear_forecast(values, periods)
    last_period = data[-1].get("period", "") if data else ""
    result = [dict(d) for d in data]
    for i, v in enumerate(fc):
        result.append({"period": f"forecast_{i + 1}", "value": v, "forecast": True})
    return result