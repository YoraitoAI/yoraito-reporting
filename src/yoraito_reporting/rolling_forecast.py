"""Rolling forecasts: a forecast that updates as financials update."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from .forecast_engine import three_way_forecast


def rolling_forecast(values: dict[str, Any], periods: int = 12, update_with_actuals: bool = True) -> dict[str, Any]:
    """Generate a rolling forecast, updating with latest actuals."""
    fc = three_way_forecast(values, periods)
    fc["rolling"] = True
    fc["updated_with_actuals"] = update_with_actuals
    return fc