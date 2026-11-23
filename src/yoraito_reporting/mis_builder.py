"""MIS workbook builder (Excel) using openpyxl.

Supports single-sheet (backwards compatible) and multi-sheet (configurable)
workbooks: income, expenses, balance sheet, cash flow, ratios.
"""

from __future__ import annotations

import io

from openpyxl import Workbook

MIS_SHEETS = ["Income", "Expenses", "Balance Sheet", "Cash Flow", "Ratios"]


def _write_sheet(ws, rows):
    if rows:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h) for h in headers])


def build_workbook(title="MIS", rows=None, sheets=None):
    """Build an Excel workbook.

    Single-sheet: ``build_workbook("MIS", [{"code": "REV", "value": 100}])``.
    Multi-sheet: ``build_workbook(sheets={"Income": [...], "Expenses": [...]})``.
    """
    wb = Workbook()
    if sheets:
        first = True
        for name, r in sheets.items():
            ws = wb.active if first else wb.create_sheet(name)
            if first:
                ws.title = str(name)[:31]
                first = False
            else:
                ws.title = str(name)[:31]
            _write_sheet(ws, r or [])
        if first:
            # no sheets provided
            ws = wb.active
            ws.title = str(title)[:31] or "MIS"
            _write_sheet(ws, rows or [])
    else:
        ws = wb.active
        ws.title = str(title)[:31] or "MIS"
        _write_sheet(ws, rows or [])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# Aliases / convenience
build_workbook_multi = build_workbook
build_mis_workbook = build_workbook


def build_mis(title="MIS", sheets=None, rows=None):
    return build_workbook(title=title, rows=rows, sheets=sheets)