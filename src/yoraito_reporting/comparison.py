"""Multi-entity comparison and ranking."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def compare_entities(entities: dict[str, dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    """Compare entities by a metric. Returns sorted list (best first)."""
    rows = []
    for name, data in entities.items():
        val = data.get(metric)
        rows.append({"entity": name, "metric": metric, "value": val})
    rows.sort(key=lambda r: (r["value"] is None, -(r["value"] if r["value"] is not None else 0)))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def rank_entities(entities: dict[str, dict[str, Any]], metrics: list[str]) -> dict[str, Any]:
    """Rank entities across multiple metrics."""
    result = {}
    for m in metrics:
        result[m] = compare_entities(entities, m)
    return result


def best_worst(entities: dict[str, dict[str, Any]], metric: str) -> dict[str, Any]:
    comp = compare_entities(entities, metric)
    if not comp:
        return {"best": None, "worst": None}
    return {"best": comp[0], "worst": comp[-1]}