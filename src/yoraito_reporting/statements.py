"""Financial statements generated from report_cells."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from yoraito_core.storage import SnapshotStore


def _rows(store: SnapshotStore, tenant_id: str, report_name: str) -> list[dict]:
    try:
        return store.sql(tenant_id, f"SELECT * FROM report_cells WHERE report_name = '{report_name}'").to_pylist()
    except Exception:
        return []


def profit_and_loss(store: SnapshotStore, tenant_id: str, mode: str = "summary") -> dict[str, Any]:
    rows = _rows(store, tenant_id, "ProfitAndLoss")
    lines = [{"label": r.get("row_label"), "amount": r.get("value_amount"), "kind": r.get("row_kind")} for r in rows]
    total_revenue = sum(Decimal(str(r.get("value_amount", 0))) for r in rows
                        if r.get("row_kind") == "data" and "revenue" in str(r.get("row_label", "")).lower())
    total_expenses = sum(Decimal(str(r.get("value_amount", 0))) for r in rows
                         if r.get("row_kind") == "data" and "expense" in str(r.get("row_label", "")).lower())
    net = total_revenue - total_expenses
    return {"type": "profit_and_loss", "mode": mode, "lines": lines,
            "total_revenue": total_revenue, "total_expenses": total_expenses, "net_income": net}


def balance_sheet(store: SnapshotStore, tenant_id: str, mode: str = "summary") -> dict[str, Any]:
    rows = _rows(store, tenant_id, "BalanceSheet")
    lines = [{"label": r.get("row_label"), "amount": r.get("value_amount"), "kind": r.get("row_kind")} for r in rows]
    assets = sum(Decimal(str(r.get("value_amount", 0))) for r in rows if "asset" in str(r.get("row_label", "")).lower())
    liabilities = sum(Decimal(str(r.get("value_amount", 0))) for r in rows if "liab" in str(r.get("row_label", "")).lower())
    equity = sum(Decimal(str(r.get("value_amount", 0))) for r in rows if "equity" in str(r.get("row_label", "")).lower())
    return {"type": "balance_sheet", "mode": mode, "lines": lines,
            "total_assets": assets, "total_liabilities": liabilities, "total_equity": equity}


def cash_flow(store: SnapshotStore, tenant_id: str, mode: str = "summary") -> dict[str, Any]:
    rows = _rows(store, tenant_id, "CashFlow")
    lines = [{"label": r.get("row_label"), "amount": r.get("value_amount"), "kind": r.get("row_kind")} for r in rows]
    net_cash = sum(Decimal(str(r.get("value_amount", 0))) for r in rows)
    return {"type": "cash_flow", "mode": mode, "lines": lines, "net_cash": net_cash}


def statements_from_rows(rows: list[dict], kind: str = "profit_and_loss", mode: str = "summary") -> dict[str, Any]:
    """Build a statement from a list of report_cells rows (no store needed)."""
    lines = [{"label": r.get("row_label"), "amount": r.get("value_amount"), "kind": r.get("row_kind")} for r in rows]
    return {"type": kind, "mode": mode, "lines": lines, "count": len(lines)}