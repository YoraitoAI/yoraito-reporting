"""Bulk edit: perform operations on multiple report components at once."""

from __future__ import annotations

from typing import Any


def bulk_duplicate(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(c) for c in components] + [dict(c) for c in components]


def bulk_delete(components: list[dict[str, Any]], ids: list[str]) -> list[dict[str, Any]]:
    return [c for c in components if c.get("id") not in ids]


def bulk_move(components: list[dict[str, Any]], ids: list[str], direction: str = "up") -> list[dict[str, Any]]:
    # Simple: move all specified components up/down by one position
    result = list(components)
    if direction == "up":
        for i in range(1, len(result)):
            if result[i].get("id") in ids and result[i - 1].get("id") not in ids:
                result[i - 1], result[i] = result[i], result[i - 1]
    else:
        for i in range(len(result) - 2, -1, -1):
            if result[i].get("id") in ids and result[i + 1].get("id") not in ids:
                result[i], result[i + 1] = result[i + 1], result[i]
    return result