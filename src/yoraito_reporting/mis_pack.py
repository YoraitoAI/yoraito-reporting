"""The monthly MIS pack as an accountant lays it out: months across, one workbook, formulas an accountant can trace.

Built from a saved dataset (the trial balances, the confirmed mapping, the adjustments and the budget). Sheets:

* **Summary P&L**   income and expenses by group, month by month and year to date; profit before tax, tax, profit after tax;
* **Summary BS**    equity, liabilities and assets by group at each month end, total, and a **Check** row that must read zero;
* **Cash flow**     the indirect cash flow for each month that has a month before it, reconciled to the cash on the balance sheet;
* **Metrics**       each cost group as a share of revenue, and the profit lines;
* **P&L vs budget** budget, actual and variance for each month and year to date (only when a budget has been loaded);
* **Surplus**       profit after tax to the amount that can be paid out (only for a month whose surplus figures were entered);
* **Adjustments**   every adjusting entry applied, with who, when and why;
* **Notes**         what the workbook is, how it was built and what it does not contain.

The figures taken from the trial balance are values; every subtotal, total, difference, percentage and check is a live Excel formula,
so the pack can be audited cell by cell. Text that came from someone's data (a ledger called ``=HYPERLINK(...)``) is written as text.
Nothing here needs ``yoraito_core`` or an LLM.
"""

from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

from . import cashflow, surplus
from .budget import to_decimal
from .trial_balance import month_key

MONEY = '#,##0.00;[Red]-#,##0.00'
PCT = '0.0%;[Red]-0.0%'
HEAD = PatternFill("solid", fgColor="F1ECDF")      # Yoraito sand (was a cool blue tint)
TOTAL = PatternFill("solid", fgColor="F4F0E6")
BAD = PatternFill("solid", fgColor="FDE0E0")
BOLD = Font(bold=True)
TAXISH = re.compile(r"income tax|current tax|deferred tax(?! liabilit| asset)|tax expense|^tax$", re.IGNORECASE)


def _text(ws, row: int, col: int, value: Any, bold: bool = False, indent: int = 0):
    c = ws.cell(row=row, column=col, value=value)
    if isinstance(value, str) and value.startswith("="):
        c.data_type = "s"                                                     # somebody's ledger name, not a formula
    if bold:
        c.font = BOLD
    if indent:
        c.alignment = Alignment(indent=indent)
    return c


def _num(ws, row: int, col: int, value: Any, bold: bool = False, fill=None, fmt: str = MONEY):
    c = ws.cell(row=row, column=col, value=float(value) if isinstance(value, (Decimal, int, float)) else value)
    c.number_format = fmt
    if bold:
        c.font = BOLD
    if fill:
        c.fill = fill
    return c


def _head(ws, row: int, labels: list[str]) -> None:
    for col, label in enumerate(labels, 1):
        c = ws.cell(row=row, column=col, value=label)
        c.font, c.fill = BOLD, HEAD
        c.alignment = Alignment(horizontal="left" if col == 1 else "right", wrap_text=True)


def _titles(ws, company: str, what: str, sub: str = "") -> None:
    _text(ws, 1, 1, company, bold=True)
    _text(ws, 2, 1, what)
    if sub:
        _text(ws, 3, 1, sub)
    ws.column_dimensions["A"].width = 52


def _amount(line: dict, month: str, key: str = "actual") -> Decimal:
    return to_decimal(((line.get("months") or {}).get(month) or {}).get(key) or 0)


def _grouped(lines: list[dict], section: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for ln in sorted((x for x in lines if x.get("section") == section), key=lambda x: (str(x.get("group") or ""), str(x.get("line")))):
        out.setdefault(str(ln.get("group") or "Other"), []).append(ln)
    return out


def _pl_sheet(wb: Workbook, data: dict, months: list[str]) -> dict:
    """Summary P&L. Returns where things are so Metrics can point at them."""
    ws = wb.create_sheet("Summary P&L")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Profit and loss statement", "Amounts as in the trial balances; subtotals and totals are formulas")
    first, ytd = 2, 2 + len(months)
    _head(ws, 5, ["PARTICULARS", *months, "YTD"])
    lines = [ln for ln in data.get("lines", []) if ln.get("months")]
    where: dict[str, Any] = {"months": months, "first": first, "groups": {}, "rows": {}}
    row = 6

    def block(section: str, rows_taken: list[int], skip_tax: bool = False) -> list[int]:
        nonlocal row
        subtotals = []
        for group, items in _grouped(lines, section).items():
            items = [ln for ln in items if (section == "expense" and bool(TAXISH.search(f"{group} {ln.get('line')}"))) == skip_tax]
            if not items:
                continue
            _text(ws, row, 1, group, bold=True)
            row += 1
            start = row
            for ln in items:
                _text(ws, row, 1, ln.get("line"), indent=1)
                for i, m in enumerate(months):
                    _num(ws, row, first + i, _amount(ln, m))
                _num(ws, row, ytd, f"=SUM({L(first)}{row}:{L(ytd - 1)}{row})")
                row += 1
            _text(ws, row, 1, f"Total {group}", bold=True)
            for i in range(len(months) + 1):
                col = first + i
                _num(ws, row, col, f"=SUM({L(col)}{start}:{L(col)}{row - 1})", bold=True, fill=TOTAL)
            where["groups"][(section, group, skip_tax)] = row
            subtotals.append(row)
            row += 2
        return subtotals

    def total_row(label: str, parts: list[int], sign_rows: list[tuple[str, int]] | None = None, key: str = "") -> int:
        nonlocal row
        _text(ws, row, 1, label, bold=True)
        for i in range(len(months) + 1):
            col = first + i
            if sign_rows is not None:
                expr = "".join(f"{s}{L(col)}{r}" for s, r in sign_rows) or "0"
            else:
                expr = "+".join(f"{L(col)}{r}" for r in parts) or "0"
            _num(ws, row, col, f"={expr}", bold=True, fill=TOTAL)
        if key:
            where["rows"][key] = row
        row += 2
        return row - 2

    inc = block("income", [])
    r_inc = total_row("TOTAL INCOME", inc, key="income")
    exp = block("expense", [])
    r_exp = total_row("TOTAL EXPENSES (before tax)", exp, key="expenses")
    r_pbt = total_row("Profit before tax", [], [("+", r_inc), ("-", r_exp)], key="pbt")
    tax = block("expense", [], skip_tax=True)
    r_tax = total_row("Tax (current and deferred)", tax, key="tax")
    r_pat = total_row("Profit after tax", [], [("+", r_pbt), ("-", r_tax)], key="pat")
    _text(ws, row, 1, "Profit margin (after tax, % of income)")
    for i in range(len(months) + 1):
        col = first + i
        _num(ws, row, col, f'=IF({L(col)}{r_inc}=0,"",{L(col)}{r_pat}/{L(col)}{r_inc})', fmt=PCT)
    ws.freeze_panes = "B6"
    for col in range(2, ytd + 1):
        ws.column_dimensions[L(col)].width = 16
    return where


def _bs_sheet(wb: Workbook, data: dict, months: list[str]) -> dict:
    ws = wb.create_sheet("Summary BS")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Balance sheet", "Closing balances at the end of each month")
    tbp = data.get("tb_periods") or {}
    have = [m for m in months if tbp.get(m, {}).get("bs_lines")]
    _head(ws, 5, ["PARTICULARS", *have])
    first = 2
    row = 6
    where: dict[str, Any] = {"months": have, "rows": {}}
    names: dict[tuple[str, str, str], dict[str, Decimal]] = {}
    order: dict[str, list[tuple[str, str]]] = {"equity": [], "liability": [], "asset": []}
    for m in have:
        for x in tbp[m]["bs_lines"]:
            key = (x["section"], str(x.get("group") or "Other"), str(x["line"]))
            names.setdefault(key, {})[m] = to_decimal(x["amount"])
    for sec in order:
        for (s, g, ln) in sorted((k for k in names if k[0] == sec), key=lambda k: (k[1], k[2])):
            order[sec].append((g, ln))

    def section(title: str, sec: str) -> int:
        nonlocal row
        _text(ws, row, 1, title, bold=True)
        row += 1
        groups: dict[str, list[str]] = {}
        for g, ln in order[sec]:
            groups.setdefault(g, []).append(ln)
        subtotals = []
        for g, lns in groups.items():
            _text(ws, row, 1, g, bold=True, indent=1)
            row += 1
            start = row
            for ln in lns:
                _text(ws, row, 1, ln, indent=2)
                for i, m in enumerate(have):
                    v = names[(sec, g, ln)].get(m)
                    if v is not None:
                        _num(ws, row, first + i, v)
                row += 1
            _text(ws, row, 1, f"Total {g}", bold=True, indent=1)
            for i in range(len(have)):
                _num(ws, row, first + i, f"=SUM({L(first + i)}{start}:{L(first + i)}{row - 1})", bold=True, fill=TOTAL)
            subtotals.append(row)
            row += 1
        if sec == "equity":                                                # the profit a month's trial balance carries before it is closed into equity
            _text(ws, row, 1, "Profit for the month in the trial balance (not yet closed to equity)", indent=1)
            for i, m in enumerate(have):
                _num(ws, row, first + i, cashflow.tb_profit(tbp[m]))
            subtotals.append(row)
            row += 1
        _text(ws, row, 1, f"TOTAL {title.upper()}", bold=True)
        for i in range(len(have)):
            col = L(first + i)
            _num(ws, row, first + i, "=" + ("+".join(f"{col}{r}" for r in subtotals) or "0"), bold=True, fill=TOTAL)
        where["rows"][sec] = row
        row += 2
        return row - 2

    r_eq = section("Equity and partners' funds", "equity")
    r_li = section("Liabilities", "liability")
    _text(ws, row, 1, "TOTAL EQUITY AND LIABILITIES", bold=True)
    for i in range(len(have)):
        _num(ws, row, first + i, f"={L(first + i)}{r_eq}+{L(first + i)}{r_li}", bold=True, fill=TOTAL)
    r_tel = row
    row += 2
    r_as = section("Assets", "asset")
    _text(ws, row, 1, "CHECK: equity and liabilities less assets (must be zero)", bold=True)
    for i in range(len(have)):
        c = _num(ws, row, first + i, f"=ROUND({L(first + i)}{r_tel}-{L(first + i)}{r_as},2)", bold=True)
    where["rows"]["check"] = row
    ws.freeze_panes = "B6"
    for col in range(2, first + len(have)):
        ws.column_dimensions[L(col)].width = 18
    return where


def _cf_sheet(wb: Workbook, data: dict, months: list[str]) -> None:
    ws = wb.create_sheet("Cash flow")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Cash flow statement (indirect method)", "Each month needs the month before it; the first month has no cash flow")
    tbp = data.get("tb_periods") or {}
    results: dict[str, dict] = {}
    for i, m in enumerate(months):
        prev = next((p for p in reversed(months[:i]) if tbp.get(p, {}).get("bs_lines")), None)
        cur = tbp.get(m)
        if prev and cur and cur.get("bs_lines"):
            results[m] = cashflow.indirect_cash_flow(tbp[prev]["bs_lines"], cur["bs_lines"], cur.get("period_profit", 0), cur.get("depreciation", 0), cashflow.tb_profit(tbp[prev]), cashflow.tb_profit(cur))
    cols = [m for m in months if m in results]
    if not cols:
        _text(ws, 5, 1, "A cash flow needs trial balances for at least two consecutive months.")
        return
    _head(ws, 5, ["PARTICULARS", *cols])
    row = 6
    totals = {}
    for sec, title in (("operating", "A. Cash flows from operating activities"), ("investing", "B. Cash flows from investing activities"), ("financing", "C. Cash flows from financing activities")):
        _text(ws, row, 1, title, bold=True)
        row += 1
        labels = []
        for m in cols:
            for r in results[m]["rows"]:
                if r["section"] == sec and r["label"] not in labels:
                    labels.append(r["label"])
        start = row
        for lab in labels:
            _text(ws, row, 1, lab, indent=1)
            for i, m in enumerate(cols):
                v = next((r["amount"] for r in results[m]["rows"] if r["section"] == sec and r["label"] == lab), 0)
                _num(ws, row, 2 + i, v)
            row += 1
        _text(ws, row, 1, f"Net cash from {sec} activities", bold=True)
        for i in range(len(cols)):
            _num(ws, row, 2 + i, f"=SUM({L(2 + i)}{start}:{L(2 + i)}{row - 1})", bold=True, fill=TOTAL)
        totals[sec] = row
        row += 2
    _text(ws, row, 1, "Net increase / (decrease) in cash", bold=True)
    for i in range(len(cols)):
        c = L(2 + i)
        _num(ws, row, 2 + i, f"={c}{totals['operating']}+{c}{totals['investing']}+{c}{totals['financing']}", bold=True, fill=TOTAL)
    r_net = row
    row += 1
    _text(ws, row, 1, "Cash at the beginning of the month")
    for i, m in enumerate(cols):
        _num(ws, row, 2 + i, results[m]["opening_cash"])
    r_open = row
    row += 1
    _text(ws, row, 1, "Cash at the end of the month (from the balance sheet)", bold=True)
    for i, m in enumerate(cols):
        _num(ws, row, 2 + i, results[m]["closing_cash"], bold=True)
    r_close = row
    row += 2
    _text(ws, row, 1, "CHECK: opening + net change - closing (must be zero; otherwise something moved that the cash flow cannot explain)", bold=True)
    for i in range(len(cols)):
        c = L(2 + i)
        _num(ws, row, 2 + i, f"=ROUND({c}{r_open}+{c}{r_net}-{c}{r_close},2)", bold=True)
    ws.freeze_panes = "B6"
    for col in range(2, 2 + len(cols)):
        ws.column_dimensions[L(col)].width = 18


def _metrics_sheet(wb: Workbook, data: dict, where: dict) -> None:
    ws = wb.create_sheet("Metrics")
    months = where["months"]
    first, ytd = where["first"], where["first"] + len(months)
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Cost groups and profit as a share of revenue", "Amounts point at 'Summary P&L'; percentages are formulas")
    heads = ["PARTICULARS"]
    for m in [*months, "YTD"]:
        heads += [m, "% of revenue"]
    _head(ws, 5, heads)
    rev_row = where["rows"]["income"]
    row = 6

    def put(label: str, src_row: int, bold: bool = False) -> None:
        nonlocal row
        _text(ws, row, 1, label, bold=bold)
        for i in range(len(months) + 1):
            src = L(first + i)
            amt, pct = 2 + i * 2, 3 + i * 2
            _num(ws, row, amt, f"='Summary P&L'!{src}{src_row}", bold=bold)
            _num(ws, row, pct, f"=IF('Summary P&L'!{src}{rev_row}=0,\"\",{L(amt)}{row}/'Summary P&L'!{src}{rev_row})", bold=bold, fmt=PCT)
        row += 1

    put("Total income", rev_row, bold=True)
    row += 1
    _text(ws, row, 1, "Expenses:", bold=True)
    row += 1
    for (section, group, tax), r in where["groups"].items():
        if section == "expense" and not tax:
            put(group, r)
    put("Total expenses", where["rows"]["expenses"], bold=True)
    row += 1
    put("Profit before tax", where["rows"]["pbt"], bold=True)
    put("Tax", where["rows"]["tax"])
    put("Profit after tax", where["rows"]["pat"], bold=True)
    ws.freeze_panes = "B6"
    for col in range(2, 2 + 2 * (len(months) + 1)):
        ws.column_dimensions[L(col)].width = 15


def _budget_sheet(wb: Workbook, data: dict, months: list[str]) -> None:
    lines = [ln for ln in data.get("lines", []) if ln.get("months")]
    if not any(_amount(ln, m, "budget") for ln in lines for m in months):
        return
    ws = wb.create_sheet("P&L vs budget")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Profit and loss against budget", "Variance = actual less budget; for an expense a positive variance is overspend")
    heads = ["PARTICULARS"]
    for m in [*months, "YTD"]:
        heads += [f"Budget {m}", f"Actual {m}", "Variance"]
    _head(ws, 5, heads)
    row = 6
    sec_rows: dict[str, list[int]] = {"income": [], "expense": []}
    n = len(months)
    for section, title in (("income", "Income"), ("expense", "Expenses")):
        _text(ws, row, 1, title, bold=True)
        row += 1
        for group, items in _grouped(lines, section).items():
            _text(ws, row, 1, group, bold=True, indent=1)
            row += 1
            for ln in items:
                _text(ws, row, 1, ln.get("line"), indent=2)
                for i, m in enumerate(months):
                    b, a, v = 2 + i * 3, 3 + i * 3, 4 + i * 3
                    _num(ws, row, b, _amount(ln, m, "budget"))
                    _num(ws, row, a, _amount(ln, m))
                    _num(ws, row, v, f"={L(a)}{row}-{L(b)}{row}")
                y = 2 + n * 3
                _num(ws, row, y, "=" + "+".join(f"{L(2 + i * 3)}{row}" for i in range(n)))
                _num(ws, row, y + 1, "=" + "+".join(f"{L(3 + i * 3)}{row}" for i in range(n)))
                _num(ws, row, y + 2, f"={L(y + 1)}{row}-{L(y)}{row}")
                sec_rows[section].append(row)
                row += 1
        row += 1
    _text(ws, row, 1, "Profit (income less expenses)", bold=True)
    for col in range(2, 2 + (n + 1) * 3):
        c = L(col)
        inc = "+".join(f"{c}{r}" for r in sec_rows["income"]) or "0"
        exp = "+".join(f"{c}{r}" for r in sec_rows["expense"]) or "0"
        _num(ws, row, col, f"=({inc})-({exp})", bold=True, fill=TOTAL)
    ws.freeze_panes = "B6"
    for col in range(2, 2 + (n + 1) * 3):
        ws.column_dimensions[L(col)].width = 15


def _surplus_sheet(wb: Workbook, data: dict, where: dict) -> None:
    """The latest month whose surplus was entered; the profit points at the Summary P&L, the totals are formulas."""
    months = where["months"]
    period = next((m for m in reversed(months) if (data.get("surplus") or {}).get(m)), None)
    s = surplus.statement(data, period) if period else None
    if not s:
        return
    ws = wb.create_sheet("Surplus")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", f"Surplus available, {s['months'][0]} to {period}", "Money out is negative; totals are formulas")
    _head(ws, 5, ["PARTICULARS", "Amount", "Total", "Where the figure comes from"])
    _text(ws, 6, 1, "Profit after tax", bold=True)
    _num(ws, 6, 3, "=" + "+".join(f"'Summary P&L'!{L(where['first'] + months.index(m))}{where['rows']['pat']}" for m in s["months"]), bold=True)
    _text(ws, 6, 4, "Summary P&L")
    row, totals = 7, [6]
    for sec in s["sections"]:
        _text(ws, row, 1, sec["title"], bold=True)
        start = row + 1
        for r, ln in enumerate(sec["lines"], start):
            _text(ws, r, 1, ln["name"], indent=1)
            _num(ws, r, 2, ln["amount"])
            _text(ws, r, 4, "Summary P&L" if ln["source"] == "report" else f"Sheet “{s['sheet']}” of the uploaded workbook, or typed in" if s["sheet"] else "Typed in")
        row = start + len(sec["lines"])
        _num(ws, row, 3, f"=SUM(B{start}:B{row - 1})", bold=True)
        totals.append(row)
        row += 1
    _text(ws, row, 1, "Surplus available", bold=True)
    _num(ws, row, 3, "=" + "+".join(f"C{r}" for r in totals), bold=True, fill=TOTAL)
    if s.get("stated_total") is not None:
        _text(ws, row + 1, 1, f"Surplus in the accountant's sheet “{s['sheet']}”")
        _num(ws, row + 1, 3, s["stated_total"])
        _text(ws, row + 2, 1, "Difference")
        _num(ws, row + 2, 3, f"=C{row}-C{row + 1}")
    for i, n in enumerate(s["notes"]):
        _text(ws, row + 4 + i, 1, n)
    for c, w in (("B", 18), ("C", 18), ("D", 50)):
        ws.column_dimensions[c].width = w


def _adjustments_sheet(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("Adjustments")
    _titles(ws, data.get("client_name") or data.get("title") or "Report", "Adjusting entries applied to the trial balances", "Each is added to its ledger before the statements are built")
    _head(ws, 5, ["LEDGER", "Month", "Debit", "Credit", "Reason", "Entered by", "Entered at"])
    adjs = data.get("adjustments") or []
    if not adjs:
        _text(ws, 6, 1, "No adjustments: the statements are the trial balances as uploaded.")
        return
    for r, a in enumerate(adjs, 6):
        _text(ws, r, 1, a["name"])
        _text(ws, r, 2, a["period"])
        _num(ws, r, 3, to_decimal(a["debit"]))
        _num(ws, r, 4, to_decimal(a["credit"]))
        _text(ws, r, 5, a["memo"])
        _text(ws, r, 6, a.get("by", ""))
        _text(ws, r, 7, a.get("at", ""))
    ws.column_dimensions["E"].width = 60
    for c in "BCDFG":
        ws.column_dimensions[c].width = 16


def _notes_sheet(wb: Workbook, data: dict, months: list[str]) -> None:
    ws = wb.create_sheet("Notes")
    ws.column_dimensions["A"].width = 110
    rows = [
        (data.get("client_name") or data.get("title") or "Report", True),
        (f"Months: {', '.join(months)}.  Generated {datetime.now(timezone.utc).strftime('%d %b %Y %H:%M UTC')} by yoraito-reporting.", False),
        ("", False),
        ("How this pack was built", True),
        ("The income, expense and balance-sheet figures are taken from the trial balances, month by month, with the ledger placement that a person confirmed. All arithmetic is exact decimal arithmetic in code; no figure was estimated or written by an AI.", False),
        ("Subtotals, totals, differences, percentages and every CHECK row in this workbook are live formulas: select a cell to see how it is made.", False),
        (f"{len(data.get('adjustments') or [])} adjusting entr{'y' if len(data.get('adjustments') or []) == 1 else 'ies'} applied: see the Adjustments sheet. Each has a reason.", False),
        ("", False),
        ("What this pack does not contain", True),
        ("Schedules that need information a trial balance does not carry: income-tax computation and tax depreciation, deferred-tax workings, provision movements, prepaid schedules, revenue in foreign currency and the exchange-rate effect, written commentary on variances. Where a schedule matters it is a separate input to the platform, not a number guessed from the trial balance.", False),
    ]
    for r, (t, b) in enumerate(rows, 1):
        c = ws.cell(row=r, column=1, value=t)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if b:
            c.font = BOLD


def build_pack(data: dict) -> bytes:
    """The workbook as ``.xlsx`` bytes. Raises ``ValueError`` when the dataset has no monthly figures."""
    months = sorted(data.get("months") or [], key=month_key)
    if not months or not any(ln.get("months") for ln in data.get("lines", [])):
        raise ValueError("This dataset has no monthly figures. Build it from trial balances, one per month, to get an MIS pack.")
    wb = Workbook()
    wb.remove(wb.active)
    where = _pl_sheet(wb, data, months)
    _bs_sheet(wb, data, months)
    _cf_sheet(wb, data, months)
    _metrics_sheet(wb, data, where)
    _budget_sheet(wb, data, months)
    _surplus_sheet(wb, data, where)
    _adjustments_sheet(wb, data)
    _notes_sheet(wb, data, months)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
