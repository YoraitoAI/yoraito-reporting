"""Consolidated budgets: consolidate budgets across entities."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def consolidate_budgets(entity_budgets: dict[str, dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Decimal] = {}
    for entity, budget in entity_budgets.items():
        for line, amount in budget.items():
            result[line] = result.get(line, Decimal(0)) + Decimal(str(amount))
    return {"consolidated": result, "entities": list(entity_budgets.keys())}