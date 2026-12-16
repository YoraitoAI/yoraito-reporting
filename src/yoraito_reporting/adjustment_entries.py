"""Adjustments: make adjustments to consolidated results."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def add_adjustment(line: str, amount: Decimal, reason: str, entity: str | None = None) -> dict[str, Any]:
    return {"line": line, "amount": amount, "reason": reason, "entity": entity}


def apply_adjustments(results: list[dict[str, Any]], adjustments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = [dict(r) for r in results]
    for adj in adjustments:
        for r in out:
            if r.get("line") == adj.get("line"):
                r["adjusted_amount"] = Decimal(str(r.get("amount", 0))) + adj["amount"]
                r["adjustment_reason"] = adj["reason"]
    return out