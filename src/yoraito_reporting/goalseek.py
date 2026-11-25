"""Goalseek: scenario analysis — 'How do we get there?'"""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def goalseek(target: Decimal, current: Decimal, driver: str, sensitivity: Decimal = Decimal("0.01")) -> dict[str, Any]:
    """Find the change needed in a driver to reach a target."""
    gap = target - current
    if sensitivity == 0:
        return {"error": "sensitivity cannot be zero"}
    change = gap / sensitivity
    return {"target": target, "current": current, "gap": gap, "driver": driver,
            "required_change": change, "sensitivity": sensitivity}


def scenario_analysis(base: dict[str, Any], scenarios: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Run multiple scenarios (best/worst/base) against base values."""
    results = []
    for name, overrides in scenarios.items():
        merged = dict(base)
        merged.update(overrides)
        results.append({"scenario": name, "values": merged})
    return results