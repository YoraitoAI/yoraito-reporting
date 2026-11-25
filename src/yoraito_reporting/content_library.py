"""Content library: ready-to-use charts, tables, financial statements (90+ items)."""

from __future__ import annotations

from typing import Any

from .charts import CHART_TYPES, get_chart

CONTENT_LIBRARY: list[dict[str, Any]] = []

modifiers = ["", "monthly", "quarterly", "annual", "comparison", "trend", "variance", "forecast"]

# Charts: 29 types x 8 modifiers = 232, take first 70
chart_items = 0
for ct in CHART_TYPES:
    for mod in modifiers:
        if chart_items >= 70:
            break
        name = f"{ct.replace('_', ' ').title()} Chart"
        if mod:
            name = f"{name} ({mod})"
        CONTENT_LIBRARY.append({"id": f"chart_{ct}_{mod}" if mod else f"chart_{ct}",
                               "type": "chart", "chart_type": ct, "modifier": mod,
                               "name": name, "description": f"A {ct} chart"})
        chart_items += 1
    if chart_items >= 70:
        break

# Tables
for t in ["kpi_table", "kpi_trends", "variance_table", "comparison_table",
          "financial_summary", "trial_balance", "account_list", "cash_flow",
          "profitability", "benchmark", "insights", "lineage"]:
    for mod in ["", "detailed", "summary"]:
        CONTENT_LIBRARY.append({"id": f"table_{t}_{mod}" if mod else f"table_{t}",
                               "type": "table", "name": f"{t.replace('_', ' ').title()} ({mod})" if mod else t.replace('_', ' ').title(),
                               "description": f"A {t} table"})

# Financial statements
for s in ["profit_and_loss", "balance_sheet", "cash_flow", "income_statement"]:
    for mode in ["summary", "detailed"]:
        CONTENT_LIBRARY.append({"id": f"stmt_{s}_{mode}", "type": "statement", "statement": s,
                               "mode": mode, "name": f"{s.replace('_', ' ').title()} ({mode})",
                               "description": f"{s} in {mode} mode"})

# Report templates
for t in ["monthly_kpi", "board_pack", "executive_summary", "cash_flow", "profitability", "variance", "trend"]:
    CONTENT_LIBRARY.append({"id": f"template_{t}", "type": "template", "name": f"{t.replace('_', ' ').title()} Template",
                           "description": f"A {t} report template"})


def list_content() -> list[dict[str, Any]]:
    return CONTENT_LIBRARY


def get_content(content_id: str) -> dict[str, Any] | None:
    for c in CONTENT_LIBRARY:
        if c["id"] == content_id:
            return c
    return None


def content_count() -> int:
    return len(CONTENT_LIBRARY)