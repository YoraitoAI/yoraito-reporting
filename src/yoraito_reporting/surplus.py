"""Surplus: how much of the year's profit can be paid out.

    Surplus = profit after tax - commitments not in the P&L - cash paid that is not in the P&L + cash received that is not in the P&L
              + costs in the P&L that used no cash

Profit, depreciation and deferred tax are taken from the report's own P&L, from the start of the financial year to the month shown. The
other lines (deposits, purchases of fixed assets, tax credits, refunds) are measured from last year's closing balance sheet, which monthly
trial balances do not carry: they are read from the accountant's "Surplus" sheet, worked out from his month-by-month balance sheet when there
is no such sheet (``from_balance_sheet``), or typed in by a person, and are always labelled so.
Every amount is signed as it affects the surplus: money out is negative.

A dataset keeps one record per month: ``data["surplus"]["Nov-26"] = {"lines": [{"kind", "name", "amount"}], "fy_start", "sheet", ...}``.
"""

from __future__ import annotations

import io
import re
from decimal import Decimal
from typing import Any

from .budget import q2, to_decimal
from .trial_balance import month_key, normalize_month

KINDS = {"commitment": "Commitments not in the P&L", "outflow": "Less: cash paid that is not in the P&L",
         "inflow": "Add: cash received that is not in the P&L", "noncash": "Add: costs in the P&L that used no cash"}
TEMPLATE = [("outflow", "Rent deposit paid"), ("outflow", "Capital expenditure"), ("outflow", "GST Input Tax Credit (ITC)"),
            ("inflow", "Tax refund received"), ("inflow", "Rent deposit returned"), ("noncash", "Property, plant and equipment written off")]
DEFAULT_FY_START = 4
MAX_LINES = 60
_SHEET = re.compile(r"\bsurplus\b", re.IGNORECASE)
_PROFIT = re.compile(r"^(net )?profit after tax", re.IGNORECASE)
_TOTAL = re.compile(r"^(net )?surplus (available|for|distributable)\b", re.IGNORECASE)
_COMMITMENT = re.compile(r"commit", re.IGNORECASE)
_BULLET = re.compile(r"^[\s\-\u2010-\u2015\u2022]+")
_HEADING = re.compile(r"^(less|add)\b", re.IGNORECASE)
_SUBTOTAL = re.compile(r"^(adjusted profit|adjustments? for|(sub)?[\s-]*total)", re.IGNORECASE)
_TIMES_ZERO = re.compile(r"\*\s*0(\.0*)?\s*(?=$|[+\-)])")
_BALANCE_SHEET = re.compile(r"^(summary bs|(summary )?balance sheet)$", re.IGNORECASE)
_CASH_FLOW = re.compile(r"^(cfs|cash ?flow( statement)?)$", re.IGNORECASE)
_BS_ROWS = {"deposits": re.compile(r"^rent(al)? deposits?$", re.IGNORECASE), "assets": re.compile(r"^gross block$", re.IGNORECASE),
            "gst": re.compile(r"^gst input tax credit\b", re.IGNORECASE), "gratuity_due": re.compile(r"^provision for gratuity$", re.IGNORECASE),
            "gratuity_fund": re.compile(r"\bgratuity fund$", re.IGNORECASE), "paid_out": re.compile(r"^share of profits? paid$", re.IGNORECASE)}
_GST_REFUND = re.compile(r"\bgst refund\b", re.IGNORECASE)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_FROM_REPORT = {"depreciation": re.compile(r"^(depreciation|amorti[sz]ation)( (and|&) (depreciation|amorti[sz]ation))?$", re.IGNORECASE),
                "deferred tax": re.compile(r"^deferred tax( expense| charge)?$", re.IGNORECASE)}


def _from_report(name: str) -> str | None:
    return next((k for k, rx in _FROM_REPORT.items() if rx.match(name.strip())), None)


def _number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    return q2(to_decimal(value))


def _heading_kind(text: str) -> str:
    if _COMMITMENT.search(text):
        return "commitment"
    if re.search(r"non[\s-]?cash", text, re.IGNORECASE):
        return "noncash"
    return "outflow" if text.lower().startswith("less") else "inflow"


def read(content: bytes) -> dict[str, Any] | None:
    """The accountant's surplus sheet as ``{"sheet", "lines", "stated_profit", "stated_total", "notes"}``.

    Without that sheet the lines are worked out from his balance sheet (see ``from_balance_sheet``); None when the file has neither."""
    import openpyxl

    try:
        values = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        formulas = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
    except Exception:
        return None
    try:
        for sheet in (s for s in values.sheetnames if _SHEET.search(s)):
            area = {"min_row": 1, "max_row": 200, "max_col": 12, "values_only": True}
            found = _read_rows(list(values[sheet].iter_rows(**area)), list(formulas[sheet].iter_rows(**area)))
            if found:
                return {"sheet": sheet, **found}
        grids = {s: [tuple(r) for r in values[s].iter_rows(min_row=1, max_row=200, max_col=40, values_only=True)] for s in values.sheetnames
                 if _BALANCE_SHEET.match(s.strip()) or _CASH_FLOW.match(s.strip())}
        flows = next((g for s, g in grids.items() if _CASH_FLOW.match(s.strip())), [])
        for sheet in (s for s in grids if _BALANCE_SHEET.match(s.strip())):
            found = from_balance_sheet(grids[sheet], flows)
            if found:
                return {"sheet": sheet, **found}
    finally:
        values.close()
        formulas.close()
    return None


def _month_table(rows: list[tuple], wanted: dict[str, re.Pattern]) -> tuple[dict[str, int], dict[str, tuple]]:
    """The month columns of a statement (month -> column) and, for each wanted name, the first row below them that carries it."""
    for i, row in enumerate(rows):
        columns: dict[str, int] = {}
        for j, cell in enumerate(row):
            month = normalize_month(cell)
            if month:
                columns.setdefault(month, j)
        if len(columns) < 2:
            continue
        first, found = min(columns.values()), {}
        for r in rows[i + 1:]:
            name = next((_BULLET.sub("", " ".join(c.split())) for c in r[:first] if isinstance(c, str) and c.strip()), "")
            for key, rx in wanted.items():
                if key not in found and rx.search(name) and any(_number(r[c]) is not None for c in columns.values()):
                    found[key] = r
        return columns, found
    return {}, {}


def from_balance_sheet(rows: list[tuple], cash_flow: list[tuple] = (), fy_start: int = DEFAULT_FY_START) -> dict[str, Any] | None:
    """The surplus lines worked out from a month-by-month balance sheet that also has last year's closing column.

    Each line is last year's closing balance less the latest month's, as the accountant's own surplus sheet does it. The GST refund comes
    from the cash flow sheet and only splits the GST line in two: the total is the same without it. None without the opening column or
    fixed assets. What a balance sheet cannot say (commitments, assets sold, payouts to hold back) is put in a note, never assumed.
    """
    columns, found = _month_table(rows, _BS_ROWS)
    if "assets" not in found:
        return None
    filled = [m for m, c in columns.items() if _number(found["assets"][c])]
    if not filled:
        return None
    period = max(filled, key=month_key)
    year, month = month_key(period)
    first = (year if month + 1 >= fy_start else year - 1, fy_start - 1)
    opening = f"{_MONTHS[(fy_start - 2) % 12]}-{first[0] if fy_start > 1 else first[0] - 1:02d}"
    if opening not in filled:
        return None

    def at(key: str, m: str) -> Decimal | None:
        return _number(found[key][columns[m]]) if key in found else None

    def change(key: str) -> Decimal | None:
        a, b = at(key, opening), at(key, period)
        return None if a is None or b is None else q2(a - b)

    def paid_in_year(row: tuple, cols: dict[str, int]) -> Decimal:
        return sum((_number(row[c]) or Decimal(0) for m, c in cols.items() if first <= month_key(m) <= (year, month)), Decimal(0))

    lines, notes, absent = [], [], []
    deposits, gst = change("deposits"), change("gst")
    if deposits is None:
        absent.append("rent deposits")
    else:
        lines.append({"kind": "inflow", "name": "Rent deposit returned", "amount": deposits} if deposits > 0 else {"kind": "outflow", "name": "Rent deposit paid", "amount": deposits})
    lines.append({"kind": "outflow", "name": "Capital expenditure", "amount": change("assets")})
    if gst is None:
        absent.append("GST input tax credit")
    else:
        flow_columns, flow = _month_table(list(cash_flow), {"refund": _GST_REFUND})
        refund = paid_in_year(flow["refund"], flow_columns) if flow else Decimal(0)
        lines.append({"kind": "outflow", "name": "GST Input Tax Credit (ITC)", "amount": q2(gst - refund)})
        if refund:
            lines.append({"kind": "inflow", "name": "GST ITC refund received", "amount": q2(refund)})
    due, fund = at("gratuity_due", period), at("gratuity_fund", period)
    if due is None or fund is None:
        absent.append("gratuity")
    else:
        lines.append({"kind": "outflow", "name": "Gratuity fund balance (net of provision)", "amount": q2(due - abs(fund))})      # the fund is shown negative inside provisions
    paid = abs(paid_in_year(found["paid_out"], columns)) if "paid_out" in found else Decimal(0)
    notes.append(f"Provisional: worked out from the balance sheet, {opening} to {period}. Confirm what it cannot show: commitments not in the P&L, and assets sold or written off."
                 + (f" Profit already paid to partners this year ({q2(paid):,}) is not taken off." if paid else ""))
    if absent:
        notes.append(f"Not found in the balance sheet, so left out: {', '.join(absent)}.")
    return {"lines": lines, "notes": notes, "period": period}


def _read_rows(rows: list[tuple], formulas: list[tuple]) -> dict[str, Any] | None:
    lines: list[dict] = []
    notes: list[str] = []
    profit = total = None
    kind = None
    for i, row in enumerate(rows):
        texts = [str(c).strip() for c in row if isinstance(c, str) and str(c).strip()]
        if not texts:
            continue
        label = " ".join(max(texts, key=len).split())
        name = _BULLET.sub("", label)
        numbers = [n for n in (_number(c) for c in row) if n is not None]
        if _PROFIT.match(name) and numbers and profit is None:
            profit = numbers[0]
        elif profit is None:
            continue                                                      # the title block
        elif _TOTAL.match(name) and numbers:
            total = numbers[-1]
            break
        elif _SUBTOTAL.match(name):
            continue
        elif _HEADING.match(label) and not numbers:
            kind = _heading_kind(label)
        elif kind and numbers:
            lines.append({"kind": kind, "name": name[:120], "amount": numbers[0]})          # a second number on the row is the block's subtotal
            formula = next((c for c in (formulas[i] if i < len(formulas) else ()) if isinstance(c, str) and c.startswith("=")), "")
            if _TIMES_ZERO.search(formula):
                notes.append(f"“{name}” is multiplied by zero in the sheet ({formula[:60]}), so it is left out of the surplus. Confirm that is intended.")
    if profit is None or total is None or not lines:
        return None
    gap = profit + sum((x["amount"] for x in lines), Decimal(0)) - total
    if abs(gap) > 1:
        notes.append(f"The lines read from the sheet do not add up to its own total: they differ by {q2(gap)}.")
    return {"lines": lines, "stated_profit": profit, "stated_total": total, "notes": notes}


def clean(record: Any) -> dict[str, Any]:
    """A record safe to store: known kinds, exact amounts, a financial-year month. Raises ``ValueError`` with a readable reason."""
    if not isinstance(record, dict) or not isinstance(record.get("lines"), list):
        raise ValueError("surplus must have a list of lines")
    if len(record["lines"]) > MAX_LINES:
        raise ValueError(f"surplus can have at most {MAX_LINES} lines")
    lines = []
    for x in record["lines"]:
        name = " ".join(str(x.get("name") or "").split())[:120]
        if x.get("kind") not in KINDS:
            raise ValueError(f"surplus: unknown kind {x.get('kind')!r}. Use one of: {', '.join(KINDS)}")
        if not name:
            raise ValueError("surplus: every line needs a name")
        lines.append({"kind": x["kind"], "name": name, "amount": q2(to_decimal(x.get("amount"), f"surplus: {name}"))})
    fy = int(record.get("fy_start") or DEFAULT_FY_START)
    if not 1 <= fy <= 12:
        raise ValueError("surplus: the financial year must start in a month from 1 to 12")
    out: dict[str, Any] = {"lines": lines, "fy_start": fy}
    if record.get("sheet"):
        out["sheet"] = str(record["sheet"])[:120]
    for k in ("stated_profit", "stated_total"):
        if record.get(k) not in (None, ""):
            out[k] = q2(to_decimal(record[k], f"surplus: {k}"))
    out["notes"] = [str(n)[:400] for n in (record.get("notes") or [])][:20]
    return out


def year_months(months: list[str], period: str, fy_start: int) -> tuple[list[str], list[str]]:
    """The report's months of the financial year up to ``period``, and the months of that year it has no figures for."""
    year, month = month_key(period)
    first = year if month + 1 >= fy_start else year - 1
    wanted, y, m = [], first, fy_start - 1
    while (y, m) <= (year, month):
        wanted.append(f"{_MONTHS[m]}-{y:02d}")
        y, m = (y + 1, 0) if m == 11 else (y, m + 1)
    have = {normalize_month(x): x for x in months}
    return [have[w] for w in wanted if w in have], [w for w in wanted if w not in have]


def statement(data: dict, period: str | None) -> dict[str, Any] | None:
    """The surplus for the financial year up to ``period``; None for a report without monthly figures."""
    lines, months = [x for x in data.get("lines") or [] if x.get("months")], data.get("months") or []
    if not period or not lines or period not in months or not normalize_month(period):
        return None
    saved = (data.get("surplus") or {}).get(period)
    record = clean(saved) if saved else {"lines": [{"kind": k, "name": n, "amount": Decimal(0)} for k, n in TEMPLATE], "fy_start": DEFAULT_FY_START, "notes": []}
    used, missing = year_months(months, period, record["fy_start"])

    def total_of(pick) -> Decimal:
        return sum((to_decimal(((x["months"].get(m)) or {}).get("actual")) for x in lines if pick(x) for m in used), Decimal(0))

    expense = lambda x: x.get("section") == "expense"  # noqa: E731
    profit = q2(total_of(lambda x: x.get("section") == "income") - total_of(expense))
    ours = {"depreciation": q2(total_of(lambda x: expense(x) and str(x.get("group") or "").lower() == "depreciation")),
            "deferred tax": q2(total_of(lambda x: expense(x) and bool(re.search(r"\bdeferred tax\b", str(x.get("line")), re.IGNORECASE))))}
    kept = [x for x in record["lines"] if not _from_report(x["name"])]
    auto = [{"kind": "noncash", "name": n.capitalize(), "amount": v, "source": "report"} for n, v in ours.items()]
    rows = [{**x, "source": "entered"} for x in kept] + auto
    sections = []
    for kind, title in KINDS.items():
        items = [r for r in rows if r["kind"] == kind]
        if items:
            sections.append({"kind": kind, "title": title, "lines": items, "total": q2(sum((r["amount"] for r in items), Decimal(0)))})
    total = q2(profit + sum((s["total"] for s in sections), Decimal(0)))
    notes = list(record["notes"])
    if missing:
        notes.append(f"The report has no figures for {', '.join(missing)}, so the profit is not the whole year to date.")
    out: dict[str, Any] = {"period": period, "months": used, "missing_months": missing, "fy_start": record["fy_start"], "entered": bool(saved), "profit": profit,
                           "sections": sections, "total": total, "notes": notes, "sheet": record.get("sheet")}
    if record.get("stated_total") is not None:
        out.update(stated_total=record["stated_total"], stated_profit=record.get("stated_profit"), difference=q2(total - record["stated_total"]))
        out["agrees"] = abs(out["difference"]) <= max(Decimal(100), abs(record["stated_total"]) / 100000)      # his sheet rounds: a few rupees on crores is not a difference
    return out
