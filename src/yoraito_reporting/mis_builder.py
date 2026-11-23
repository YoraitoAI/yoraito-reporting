"""MIS workbook builder (Excel) using yoraito_core.excel (shared writer)."""

from __future__ import annotations

import io

from yoraito_core.excel import WorkbookBuilder

MIS_SHEETS = ["Income", "Expenses", "Balance Sheet", "Cash Flow", "Ratios"]


def build_workbook(title="MIS", rows=None, sheets=None):
    """Build an Excel workbook.

    Single-sheet: ``build_workbook("MIS", [{"code": "REV", "value": 100}])``.
    Multi-sheet: ``build_workbook(sheets={"Income": [...], "Expenses": [...]})``.
    """
    builder = WorkbookBuilder(title=title)
    if sheets:
        for name, r in sheets.items():
            builder.add_sheet(str(name)[:31], r or [])
    else:
        builder.add_sheet(str(title)[:31] or "MIS", rows or [])
    buf = io.BytesIO()
    builder.workbook.save(buf)
    return buf.getvalue()


build_workbook_multi = build_workbook
build_mis_workbook = build_workbook


def build_mis(title="MIS", sheets=None, rows=None):
    return build_workbook(title=title, rows=rows, sheets=sheets)