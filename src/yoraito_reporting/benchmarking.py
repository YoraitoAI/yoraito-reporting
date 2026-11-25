"""Group benchmarking: compare entities, percentile ranking, segmentation."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def percentile_rank(values: list[Decimal], value: Decimal) -> Decimal:
    """Percentile rank of value within values (0-100)."""
    if not values:
        return Decimal(0)
    below = sum(1 for v in values if v < value)
    equal = sum(1 for v in values if v == value)
    n = len(values)
    return (Decimal(below) + Decimal(equal) / 2) / Decimal(n) * 100


def benchmark(entities: dict[str, dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    """Benchmark entities by a metric with percentile ranks."""
    values = [Decimal(str(e.get(metric, 0))) for e in entities.values()]
    rows = []
    for name, data in entities.items():
        val = Decimal(str(data.get(metric, 0)))
        pr = percentile_rank(values, val)
        rows.append({"entity": name, "metric": metric, "value": val, "percentile": pr})
    rows.sort(key=lambda r: r["value"], reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def segment(entities: dict[str, dict[str, Any]], metric: str, segments: int = 4) -> dict[str, list[str]]:
    """Segment entities into quartiles (or N segments) by metric."""
    ranked = benchmark(entities, metric)
    if not ranked:
        return {}
    size = len(ranked) // segments or 1
    result: dict[str, list[str]] = {}
    for i, r in enumerate(ranked):
        seg = min(i // size, segments - 1)
        label = f"segment_{seg + 1}"
        result.setdefault(label, []).append(r["entity"])
    return result


def anonymize(entities: dict[str, dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    """Anonymized benchmark (entity names replaced with labels)."""
    rows = benchmark(entities, metric)
    for i, r in enumerate(rows):
        r["entity"] = f"Company {i + 1}"
    return rows