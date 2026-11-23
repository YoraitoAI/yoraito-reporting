"""MIS mapping config (config-driven head-to-line mapping)."""

from __future__ import annotations

from .mappings import MappingRule

# Reuse mapping module; provide MIS-specific default rules.
MIS_RULES = [
    MappingRule(("revenue", "income", "sales"), "REV", "Revenue", "income"),
    MappingRule(("cost of goods", "cogs"), "COGS", "Cost of Goods Sold", "expense"),
    MappingRule(("operating",), "OPEX", "Operating Expenses", "expense"),
]