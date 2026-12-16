"""Non-financial consolidation: aggregate non-financial results for groups."""

from __future__ import annotations

from typing import Any


def consolidate_non_financial(entities: dict[str, dict[str, Any]], metric: str) -> dict[str, Any]:
    total = sum(v.get(metric, 0) for v in entities.values())
    return {"metric": metric, "total": total, "entities": {k: v.get(metric, 0) for k, v in entities.items()}}