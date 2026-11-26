"""Portfolio management: multi-company view, monitor/identify/engage."""

from __future__ import annotations

from typing import Any

from .insights import portfolio_summary, alerts_dashboard, kpi_tracking
from .comparison import compare_entities, best_worst


def portfolio_view(entities: dict[str, dict[str, Any]], metrics: list[str]) -> dict[str, Any]:
    return {
        "entities": list(entities.keys()),
        "count": len(entities),
        "metrics": metrics,
        "summary": portfolio_summary(entities, metrics),
        "alerts": alerts_dashboard(entities),
        "rankings": {m: compare_entities(entities, m) for m in metrics},
    }


def monitor(entities: dict[str, dict[str, Any]], metric: str, threshold: float) -> list[dict[str, Any]]:
    alerts = []
    for name, data in entities.items():
        val = data.get(metric, 0)
        if val is not None and float(val) < threshold:
            alerts.append({"entity": name, "metric": metric, "value": val, "threshold": threshold,
                           "message": f"{name}: {metric} below threshold"})
    return alerts


def identify(entities: dict[str, dict[str, Any]], metric: str) -> dict[str, Any]:
    return best_worst(entities, metric)


def engage(entities: dict[str, dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    return compare_entities(entities, metric)