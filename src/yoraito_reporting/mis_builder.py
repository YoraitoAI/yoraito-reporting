"""MIS workbook builder (Excel) using openpyxl."""

from __future__ import annotations

import io

from openpyxl import Workbook


def build_workbook(title: str, rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31] or "MIS"
    if rows:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h) for h in headers])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()