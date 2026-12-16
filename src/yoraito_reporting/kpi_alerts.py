"""KPI alert logic: check thresholds and trigger alerts."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from yoraito_reporting.kpi import KPI_REGISTRY


def check_alerts(values: dict[str, Any]) -> list[dict[str, Any]]:
    alerts = []
    for kpi in KPI_REGISTRY.values():
        val = values.get(kpi.code)
        if val is None:
            continue
        dval = Decimal(str(val))
        if kpi.threshold_red is not None and dval <= kpi.threshold_red:
            alerts.append({"kpi": kpi.code, "level": "red", "value": dval,
                           "threshold": kpi.threshold_red, "message": f"{kpi.name} below red threshold"})
        elif kpi.threshold_green is not None and dval >= kpi.threshold_green:
            alerts.append({"kpi": kpi.code, "level": "green", "value": dval,
                           "threshold": kpi.threshold_green, "message": f"{kpi.name} above green threshold"})
    return alerts


def has_alerts(values: dict[str, Any]) -> bool:
    return len(check_alerts(values)) > 0