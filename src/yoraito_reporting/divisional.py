"""Divisional analysis: performance by tracking categories, classes, locations, departments."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def divisional_summary(rows: list[dict[str, Any]], dimension: str = "department") -> list[dict[str, Any]]:
    """Aggregate metrics by a dimension (department, class, location, job)."""
    groups: dict[str, dict[str, Decimal]] = {}
    for r in rows:
        key = r.get(dimension, "Unknown")
        if key not in groups:
            groups[key] = {"revenue": Decimal(0), "expenses": Decimal(0), "count": Decimal(0)}
        groups[key]["revenue"] += Decimal(str(r.get("revenue", 0)))
        groups[key]["expenses"] += Decimal(str(r.get("expenses", 0)))
        groups[key]["count"] += 1
    result = []
    for key, v in groups.items():
        result.append({"dimension": dimension, "value": key, "revenue": v["revenue"],
                       "expenses": v["expenses"], "net": v["revenue"] - v["expenses"],
                       "count": int(v["count"])})
    result.sort(key=lambda r: r["revenue"], reverse=True)
    return result


def divisional_comparison(divisions: list[dict[str, Any]], metric: str = "revenue") -> list[dict[str, Any]]:
    """Compare divisions by a metric."""
    rows = sorted(divisions, key=lambda d: d.get(metric, 0), reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows