"""Consolidated forecasting: forecast across multiple entities."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from .forecast_engine import three_way_forecast


def consolidated_forecast(entities: dict[str, dict[str, Any]], periods: int = 12) -> dict[str, Any]:
    entity_forecasts = {}
    consolidated_pl = []
    for name, values in entities.items():
        fc = three_way_forecast(values, periods)
        entity_forecasts[name] = fc
    # Sum across entities
    if entity_forecasts:
        pl_len = len(next(iter(entity_forecasts.values()))["pl"])
        for i in range(pl_len):
            rev = sum(Decimal(str(ef["pl"][i]["revenue"])) for ef in entity_forecasts.values())
            ni = sum(Decimal(str(ef["pl"][i]["net_income"])) for ef in entity_forecasts.values())
            consolidated_pl.append({"period": f"F{i+1}", "revenue": rev, "net_income": ni})
    return {"entities": entity_forecasts, "consolidated": consolidated_pl, "periods": periods}