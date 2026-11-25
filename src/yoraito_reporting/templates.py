"""Report template library."""

from __future__ import annotations

from typing import Any


TEMPLATES: dict[str, dict[str, Any]] = {
    "monthly_kpi": {
        "name": "Monthly KPI Report",
        "sections": ["kpi_summary", "variance", "trend"],
        "description": "Monthly KPI summary with variance and trend",
    },
    "board_pack": {
        "name": "Board Pack",
        "sections": ["executive_summary", "kpi_dashboard", "financial_statements", "variance", "charts"],
        "description": "Full board pack with charts and commentary",
    },
    "executive_summary": {
        "name": "Executive Summary",
        "sections": ["executive_summary", "kpi_summary"],
        "description": "One-page executive summary",
    },
    "cash_flow": {
        "name": "Cash Flow Report",
        "sections": ["cash_flow_summary", "cash_waterfall", "forecast"],
        "description": "Cash flow analysis and forecast",
    },
    "profitability": {
        "name": "Profitability Report",
        "sections": ["profitability_summary", "margins", "breakeven"],
        "description": "Profitability analysis with margins and breakeven",
    },
}


def list_templates() -> list[dict[str, Any]]:
    return [{"id": k, **v} for k, v in TEMPLATES.items()]


def get_template(template_id: str) -> dict[str, Any] | None:
    return TEMPLATES.get(template_id)


def apply_template(template_id: str, data: dict[str, Any]) -> dict[str, Any]:
    t = get_template(template_id)
    if not t:
        return {"error": "template not found"}
    return {"template": t["name"], "sections": t["sections"], "data": data}