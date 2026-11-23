"""Config-driven head-to-line mapping (from reedai mapping pattern)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class MappingRule:
    keywords: tuple[str, ...]
    line_code: str
    line_label: str
    section: str = ""


@dataclass
class MappingResult:
    mapped: dict[str, str]  # head_label -> line_code
    unknown: list[str]


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def map_heads(heads: Iterable[str], rules: list[MappingRule]) -> MappingResult:
    mapped: dict[str, str] = {}
    unknown: list[str] = []
    for head in heads:
        nh = _norm(head)
        matched = False
        for rule in rules:
            if all(kw.lower() in nh for kw in rule.keywords):
                mapped[head] = rule.line_code
                matched = True
                break
        if not matched:
            unknown.append(head)
    return MappingResult(mapped=mapped, unknown=unknown)


def default_rules() -> list[MappingRule]:
    return [
        MappingRule(("revenue",), "REV", "Revenue", "income"),
        MappingRule(("cost of goods",), "COGS", "Cost of Goods Sold", "expense"),
        MappingRule(("cogs",), "COGS", "Cost of Goods Sold", "expense"),
        MappingRule(("operating", "expense"), "OPEX", "Operating Expenses", "expense"),
        MappingRule(("cash",), "CASH", "Cash", "asset"),
    ]