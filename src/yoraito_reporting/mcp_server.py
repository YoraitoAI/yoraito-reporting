"""MCP server exposing reporting tools (read-only, code-executed; no AI numbers)."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from . import __version__
from .kpi import default_kpis
from .kpi_engine import compute_kpis
from .query import run_sql
from .lineage import LineageStore
from .executive_summary import generate
from .report_pack import build as build_report_pack, to_markdown as report_pack_md
from .mis_builder import build_workbook
from .board_pack import build_pdf, build_pptx
from .ai import draft_commentary, suggest_anomaly

server = MCPServer("yoraito-reporting", instructions="Financial reporting tools. All numbers from code/SQL.", version=__version__)


@server.tool()
def reporting_kpi_dashboard(values: dict[str, Any]) -> list[dict]:
    """Return KPI values computed by code from the supplied metrics."""
    computed = compute_kpis(values)
    return [{"code": k.code, "name": k.name, "value": str(computed.get(k.code))} for k in default_kpis()]


@server.tool()
def reporting_query(tenant_id: str, sql: str) -> list[dict]:
    """Run read-only SQL against the reporting Parquet lake."""
    if not sql.strip().lower().startswith("select"):
        raise ValueError("only SELECT queries are allowed")
    from yoraito_core.storage import SnapshotStore
    from .paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    return run_sql(store, tenant_id, sql)


@server.tool()
def reporting_lineage(kpi_id: str, period: str | None = None, tenant_id: str = "default") -> list[dict]:
    """Drill-down lineage records for a KPI (from persisted store)."""
    from yoraito_core.storage import SnapshotStore
    from .paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    return LineageStore.drill_down(store, tenant_id, kpi_id, period)


@server.tool()
def reporting_executive_summary(values: dict[str, Any]) -> str:
    """Deterministic executive summary from financial data (no AI numbers)."""
    return generate(values)


@server.tool()
def reporting_variance_analysis(actual: float, budget: float | None = None,
                              prior_year: float | None = None) -> dict[str, Any]:
    """Variance analysis (actual vs budget / prior year)."""
    from .variance import variance_analysis
    from decimal import Decimal
    return variance_analysis(Decimal(str(actual)),
                             budget=Decimal(str(budget)) if budget is not None else None,
                             prior_year=Decimal(str(prior_year)) if prior_year is not None else None)


@server.tool()
def reporting_anomaly(series: list[float]) -> str:
    """Anomaly narrative via LLM (numbers computed by code)."""
    def llm(p):
        return "Anomalies: " + str(series)
    return suggest_anomaly(llm, series)


@server.tool()
def reporting_mis_workbook(title: str, rows: list[dict]) -> str:
    """Generate an MIS workbook (returns byte length; file written by caller)."""
    data = build_workbook(title, rows)
    return f"generated {len(data)} bytes"


@server.tool()
def reporting_board_pack_pdf(title: str, lines: list[str],
                            commentary: str | None = None) -> str:
    data = build_pdf(title, lines, commentary=commentary)
    return f"generated {len(data)} bytes"


@server.tool()
def reporting_board_pack_pptx(title: str, slides: list[str],
                             commentary: str | None = None) -> str:
    data = build_pptx(title, slides, commentary=commentary)
    return f"generated {len(data)} bytes"


@server.tool()
def reporting_trend(data: list[dict]) -> list[dict]:
    """Trend analysis: moving averages, growth rates, anomaly flags."""
    from .trend import trend_analysis
    return trend_analysis(data)


@server.tool()
def reporting_statements(tenant_id: str, kind: str = "profit_and_loss") -> dict:
    """Financial statements from the lake."""
    from .statements import profit_and_loss, balance_sheet, cash_flow
    from yoraito_core.storage import SnapshotStore
    from .paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    if kind == "balance_sheet":
        return balance_sheet(store, tenant_id)
    if kind == "cash_flow":
        return cash_flow(store, tenant_id)
    return profit_and_loss(store, tenant_id)


@server.tool()
def reporting_comparison(entities: dict, metric: str) -> list[dict]:
    """Compare entities by a metric."""
    from .comparison import compare_entities
    return compare_entities(entities, metric)


def register(target, context) -> None:
    """yoraito-mcp pack: the same reporting tools on the shared server, audited there."""
    for tool in server._tool_manager.list_tools():
        target.tool(name=tool.name, description=tool.description)(tool.fn)


def main():
    from yoraito_core.mcp import serve_stdio
    serve_stdio(server)


if __name__ == "__main__":
    main()