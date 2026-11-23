"""MCP server exposing reporting tools."""

from __future__ import annotations

from typing import Any

from .kpi import default_kpis
from .query import run_sql
from .lineage import LineageStore


def kpi_dashboard(values: dict[str, Any]) -> list[dict]:
    from .kpi_engine import compute_kpis
    computed = compute_kpis(values)
    return [{"code": k.code, "name": k.name, "value": str(computed.get(k.code))} for k in default_kpis()]


def reporting_query(store, tenant_id: str, sql: str) -> list[dict]:
    return run_sql(store, tenant_id, sql)


def reporting_lineage(store: LineageStore, kpi_id: str, period: str | None = None) -> list[dict]:
    return [{"kpi_id": r.kpi_id, "period": r.period, "source_id": r.source_id,
             "source_type": r.source_type} for r in store.for_kpi(kpi_id, period)]


def main():
    try:
        import mcp  # noqa: F401
    except ImportError:
        print("mcp extra not installed; install yoraito-core[mcp]")
        return
    print("yoraito-reporting MCP server: mcp available but full wiring is a future slice.")


if __name__ == "__main__":
    main()