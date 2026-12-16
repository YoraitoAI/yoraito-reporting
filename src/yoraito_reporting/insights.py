"""Insights dashboard: portfolio management, alerts, KPI tracking across groups."""

from __future__ import annotations

from typing import Any

from yoraito_reporting.kpi_alerts import check_alerts
from yoraito_reporting.comparison import compare_entities, best_worst


def portfolio_summary(entities: dict[str, dict[str, Any]], metrics: list[str]) -> dict[str, Any]:
    result = {}
    for m in metrics:
        result[m] = best_worst(entities, m)
    return result


def alerts_dashboard(entities: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    alerts = []
    for name, data in entities.items():
        for a in check_alerts(data):
            a["entity"] = name
            alerts.append(a)
    return alerts


def kpi_tracking(entities: dict[str, dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    return compare_entities(entities, metric)