"""A real management (MIS) workbook: budget vs actual with live formulas, drivers, ratios, FX split and checks.

``mis_builder.build_workbook`` writes whatever rows it is given into sheets. This builds the report a finance team
actually sends: a Summary sheet with the narrative and headline variances, a P&L sheet where totals, variances,
percentages and profit impact are **Excel formulas** (so a reviewer can click a cell and audit it, and edit a budget and
watch it update), a Drivers sheet, a "% of revenue" sheet, and optionally the volume/FX split and the reliability checks.

Written with ``openpyxl`` directly so it has no dependency on ``yoraito_core``.
"""

from __future__ import annotations

import io
import re
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .budget import EXPENSE, INCOME, to_decimal

MONEY = '#,##0.00;[Red]-#,##0.00'
PCT = '0.0%;[Red]-0.0%'
HEAD = PatternFill("solid", fgColor="F1ECDF")      # Yoraito sand (was a cool blue tint)
TOTAL = PatternFill("solid", fgColor="F4F0E6")
FILLS = {"favourable": PatternFill("solid", fgColor="D4EDDA"), "adverse": PatternFill("solid", fgColor="FDE0E0"),
         "unbudgeted": PatternFill("solid", fgColor="FFF3CD"), "on_track": PatternFill(fill_type=None)}
CHECK_FILLS = {"pass": FILLS["favourable"], "warn": FILLS["unbudgeted"], "fail": FILLS["adverse"]}
SHEET_BAD = set('[]:*?/\\')


def _n(value: Any) -> float | None:
    """A cell value: Excel has no Decimal, so cells hold floats (the exact Decimals stay in the engine)."""
    return None if value is None else float(to_decimal(value))


def _title(name: str) -> str:
    return ("".join("-" if c in SHEET_BAD else c for c in name) or "Sheet")[:31]


def _header(ws, row: int, labels: list[str]) -> None:
    for col, label in enumerate(labels, 1):
        c = ws.cell(row=row, column=col, value=label)
        c.font, c.fill = Font(bold=True), HEAD
        c.alignment = Alignment(horizontal="left" if col == 1 else "right", wrap_text=True)


def _widths(ws, widths: dict[int, int]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = w


def _pl_sheet(wb: Workbook, bva: dict, currency: str) -> None:
    ws = wb.create_sheet("P&L")
    ws["A1"] = f"Profit & loss: budget vs actual{f' ({currency})' if currency else ''}"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Variance, percentage, impact and totals are formulas. Impact is the effect on profit (income above budget helps, expenses above budget hurt)."
    _header(ws, 4, ["Line", "Budget", "Actual", "Variance", "Variance %", "Impact on profit", "Status"])
    row = 5
    totals: dict[str, int] = {}
    for section, label in ((INCOME, "Income"), (EXPENSE, "Expenses")):
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        row += 1
        first = row
        for r in (x for x in bva["rows"] if x["section"] == section):
            ws.cell(row=row, column=1, value=r["line"] + (f"  ({r['group']})" if r.get("group") else ""))
            ws.cell(row=row, column=2, value=_n(r["budget"]))
            ws.cell(row=row, column=3, value=_n(r["actual"]))
            ws.cell(row=row, column=4, value=f"=C{row}-B{row}")
            ws.cell(row=row, column=5, value=f'=IF(B{row}=0,"",D{row}/ABS(B{row}))')
            ws.cell(row=row, column=6, value=f"=D{row}" if section == INCOME else f"=-D{row}")
            status = ws.cell(row=row, column=7, value=r["status"].replace("_", " "))
            status.fill = FILLS.get(r["status"], FILLS["on_track"])
            row += 1
        ws.cell(row=row, column=1, value=f"Total {label.lower()}").font = Font(bold=True)
        for col in (2, 3):
            L = get_column_letter(col)
            ws.cell(row=row, column=col, value=f"=SUM({L}{first}:{L}{row - 1})" if row > first else 0)
        ws.cell(row=row, column=4, value=f"=C{row}-B{row}")
        ws.cell(row=row, column=5, value=f'=IF(B{row}=0,"",D{row}/ABS(B{row}))')
        ws.cell(row=row, column=6, value=f"=D{row}" if section == INCOME else f"=-D{row}")
        totals[section] = row
        row += 2
    ws.cell(row=row, column=1, value="Net profit").font = Font(bold=True)
    for col in (2, 3):
        L = get_column_letter(col)
        ws.cell(row=row, column=col, value=f"={L}{totals[INCOME]}-{L}{totals[EXPENSE]}")
    ws.cell(row=row, column=4, value=f"=C{row}-B{row}")
    ws.cell(row=row, column=5, value=f'=IF(B{row}=0,"",D{row}/ABS(B{row}))')
    ws.cell(row=row, column=6, value=f"=D{row}")
    net_status = ws.cell(row=row, column=7, value=bva["net"]["status"].replace("_", " "))
    net_status.fill = FILLS.get(bva["net"]["status"], FILLS["on_track"])
    for r in range(5, row + 1):
        for col in (2, 3, 4, 6):
            ws.cell(row=r, column=col).number_format = MONEY
        ws.cell(row=r, column=5).number_format = PCT
        if ws.cell(row=r, column=1).value and str(ws.cell(row=r, column=1).value).startswith(("Total", "Net")):
            for col in range(1, 8):
                ws.cell(row=r, column=col).fill = TOTAL
                ws.cell(row=r, column=col).font = Font(bold=True)
    ws.freeze_panes = "B5"
    _widths(ws, {1: 38, 2: 16, 3: 16, 4: 16, 5: 12, 6: 18, 7: 14})


def _summary_sheet(wb: Workbook, title: str, period: str, bva: dict, narrative_text: str | None, checks: dict | None) -> None:
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=15)
    if period:
        ws["A2"] = period
    _header(ws, 4, ["", "Budget", "Actual", "Variance", "Variance %", "Status"])
    for i, (label, key) in enumerate((("Income", "income"), ("Expenses", "expenses"), ("Net profit", "net")), 5):
        s = bva[key]
        ws.cell(row=i, column=1, value=label).font = Font(bold=True)
        ws.cell(row=i, column=2, value=_n(s["budget"])).number_format = MONEY
        ws.cell(row=i, column=3, value=_n(s["actual"])).number_format = MONEY
        ws.cell(row=i, column=4, value=_n(s["variance"])).number_format = MONEY
        pct = ws.cell(row=i, column=5, value=None if s["variance_pct"] is None else float(s["variance_pct"]) / 100)
        pct.number_format = PCT
        st = ws.cell(row=i, column=6, value=s["status"].replace("_", " "))
        st.fill = FILLS.get(s["status"], FILLS["on_track"])
    row = 9
    if checks and checks.get("has_data"):
        ws.cell(row=row, column=1, value="Reliability checks").font = Font(bold=True)
        ws.cell(row=row, column=2, value=f"{checks['pass']} pass, {checks['warn']} warn, {checks['fail']} fail; "
                                         + ("sign-off gate open" if checks["gate_open"] else "sign-off gate CLOSED"))
        row += 2
    if narrative_text:
        ws.cell(row=row, column=1, value="Commentary").font = Font(bold=True)
        row += 1
        for line in narrative_text.splitlines():
            if line.strip():
                c = ws.cell(row=row, column=1, value=line.replace("**", "").replace("_", "").lstrip("- ").strip())
                c.alignment = Alignment(wrap_text=True, vertical="top")
                ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
                ws.row_dimensions[row].height = 32 if len(line) > 90 else 18
                row += 1
    _widths(ws, {1: 26, 2: 18, 3: 18, 4: 18, 5: 14, 6: 16})


def _drivers_sheet(wb: Workbook, groups: list[dict]) -> None:
    ws = wb.create_sheet("Drivers")
    ws["A1"] = "What explains the variance"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Groups are ordered by their effect on profit; under each, the lines that explain most of it."
    _header(ws, 4, ["Group / line", "Budget", "Actual", "Variance", "Impact on profit"])
    row = 5
    for g in groups:
        ws.cell(row=row, column=1, value=f"{g['group']} ({g['section']})").font = Font(bold=True)
        for col, key in ((2, "budget"), (3, "actual"), (4, "variance"), (5, "profit_impact")):
            c = ws.cell(row=row, column=col, value=_n(g[key]))
            c.number_format, c.font = MONEY, Font(bold=True)
        row += 1
        for d in g["drivers"]:
            ws.cell(row=row, column=1, value="    " + d["line"])
            for col, key in ((2, "budget"), (3, "actual"), (4, "variance"), (5, "profit_impact")):
                ws.cell(row=row, column=col, value=_n(d[key])).number_format = MONEY
            row += 1
    _widths(ws, {1: 40, 2: 16, 3: 16, 4: 16, 5: 18})


def _ratios_sheet(wb: Workbook, ratios: list[dict]) -> None:
    ws = wb.create_sheet("% of revenue")
    ws["A1"] = "Each line as a share of revenue"
    ws["A1"].font = Font(bold=True, size=13)
    _header(ws, 3, ["Line", "Section", "Actual", "% of revenue"])
    for i, r in enumerate(ratios, 4):
        ws.cell(row=i, column=1, value=r["line"])
        ws.cell(row=i, column=2, value=r["section"])
        ws.cell(row=i, column=3, value=_n(r["actual"])).number_format = MONEY
        ws.cell(row=i, column=4, value=None if r["pct_of_revenue"] is None else float(r["pct_of_revenue"]) / 100).number_format = PCT
    _widths(ws, {1: 38, 2: 12, 3: 18, 4: 14})


def _fx_sheet(wb: Workbook, fx: dict) -> None:
    ws = wb.create_sheet("Revenue FX")
    ws["A1"] = "Revenue variance: volume vs exchange rate"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Volume = (actual - budget foreign amount) x budget rate. FX = actual foreign amount x (actual - budget rate). They add to the total."
    _header(ws, 4, ["Line", "Budget (foreign)", "Actual (foreign)", "Budget rate", "Actual rate", "Budget (base)", "Actual (base)",
                    "Total variance", "Volume", "FX"])
    keys = ["budget_foreign", "actual_foreign", "budget_rate", "actual_rate", "budget_base", "actual_base",
            "total_variance", "volume_variance", "fx_variance"]
    for i, l in enumerate(fx["lines"], 5):
        ws.cell(row=i, column=1, value=l["name"])
        for col, k in enumerate(keys, 2):
            ws.cell(row=i, column=col, value=_n(l[k])).number_format = MONEY if "rate" not in k else "0.0000"
    t, r = fx["total"], 5 + len(fx["lines"])
    ws.cell(row=r, column=1, value="Total").font = Font(bold=True)
    for col, k in ((6, "budget_base"), (7, "actual_base"), (8, "total_variance"), (9, "volume_variance"), (10, "fx_variance")):
        c = ws.cell(row=r, column=col, value=_n(t[k]))
        c.number_format, c.font, c.fill = MONEY, Font(bold=True), TOTAL
    _widths(ws, {1: 30, **{c: 16 for c in range(2, 11)}})


def _checks_sheet(wb: Workbook, checks: dict) -> None:
    ws = wb.create_sheet("Checks")
    ws["A1"] = "Reliability checks"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = (f"{checks['pass']} pass, {checks['warn']} warn, {checks['fail']} fail ({checks['critical']} critical). "
                + ("Sign-off gate open." if checks["gate_open"] else "Sign-off gate CLOSED."))
    _header(ws, 4, ["Check", "Result", "Severity", "Detail"])
    for i, c in enumerate(checks["checks"], 5):
        ws.cell(row=i, column=1, value=c["check"])
        res = ws.cell(row=i, column=2, value=c["status"])
        res.fill = CHECK_FILLS.get(c["status"], TOTAL)
        ws.cell(row=i, column=3, value=c["severity"])
        d = ws.cell(row=i, column=4, value=c["detail"])
        d.alignment = Alignment(wrap_text=True, vertical="top")
    _widths(ws, {1: 46, 2: 10, 3: 12, 4: 90})


# the only formulas this module writes; any other cell that begins with "=" came from someone's data and must stay text
_OWN_FORMULA = re.compile(r'^=(-?D\d+|[BC]\d+-[BC]\d+|SUM\([BC]\d+:[BC]\d+\)|IF\(B\d+=0,"",D\d+/ABS\(B\d+\)\))$')


def _neutralise_formulas(wb: Workbook) -> None:
    """A ledger, line or client named ``=HYPERLINK(...)`` would otherwise run when the reviewer opens the workbook."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f" and isinstance(cell.value, str) and not _OWN_FORMULA.match(cell.value):
                    cell.data_type = "s"


def build_mis_report(title: str, bva: dict, *, period: str = "", currency: str = "", narrative_text: str | None = None,
                     ratios: list[dict] | None = None, groups: list[dict] | None = None, fx: dict | None = None,
                     checks: dict | None = None) -> bytes:
    """The MIS workbook as ``.xlsx`` bytes, from the results of ``budget_vs_actual`` and the other analyses."""
    wb = Workbook()
    _summary_sheet(wb, title, period, bva, narrative_text, checks)
    _pl_sheet(wb, bva, currency)
    if groups:
        _drivers_sheet(wb, groups)
    if ratios:
        _ratios_sheet(wb, ratios)
    if fx and fx.get("lines"):
        _fx_sheet(wb, fx)
    if checks and checks.get("has_data"):
        _checks_sheet(wb, checks)
    _neutralise_formulas(wb)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
