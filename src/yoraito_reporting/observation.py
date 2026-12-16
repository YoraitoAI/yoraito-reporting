"""Observation: automatically show positive/negative comments based on rules."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def evaluate_rules(rules: list[dict[str, Any]], values: dict[str, Any]) -> list[str]:
    messages = []
    for rule in rules:
        kpi = rule.get("kpi")
        threshold = Decimal(str(rule.get("threshold", 0)))
        val = values.get(kpi)
        if val is None:
            continue
        dval = Decimal(str(val))
        if rule.get("operator") == ">" and dval > threshold:
            messages.append(rule.get("message", f"{kpi} exceeded threshold"))
        elif rule.get("operator") == "<" and dval < threshold:
            messages.append(rule.get("message", f"{kpi} below threshold"))
    return messages


def auto_observe(values: dict[str, Any], rules: list[dict[str, Any]] | None = None) -> list[str]:
    if not rules:
        return []
    return evaluate_rules(rules, values)