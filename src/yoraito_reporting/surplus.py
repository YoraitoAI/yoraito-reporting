"""Surplus: how much of the year's profit can be paid out.

    Surplus = profit after tax - commitments not in the P&L - cash paid that is not in the P&L + cash received that is not in the P&L
              + costs in the P&L that used no cash

Profit, depreciation and deferred tax are taken from the report's own P&L, from the start of the financial year to the month shown. The
other lines (deposits, purchases of fixed assets, tax credits, refunds) are measured from last year's closing balance sheet, which monthly
trial balances do not carry: they are read from the accountant's "Surplus" sheet or typed in by a person, and are always labelled so.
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
    """The accountant's surplus sheet as ``{"sheet", "lines", "stated_profit", "stated_total", "notes"}``, or None when there is none."""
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
    finally:
        values.close()
        formulas.close()
    return None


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
    names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    wanted, y, m = [], first, fy_start - 1
    while (y, m) <= (year, month):
        wanted.append(f"{names[m]}-{y:02d}")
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
