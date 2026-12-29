"""Budget vs actual: variance with a meaning, the drivers behind it, and budget-file import.

``variance.py`` subtracts two numbers. A reader of a management report needs more: *is this good or bad news* (a
revenue shortfall and a cost overrun are both negative for profit, but one is "under budget" and the other "over"),
*is it big enough to care about*, and *which lines explain it*. This module adds that.

* **favourable / adverse** depends on the line's section: income above budget is favourable, expenses above budget are
  adverse.
* **tolerance** (default 5%) separates ``on_track`` from a real variance; a line with actuals but no budget is
  ``unbudgeted`` (a different problem from being over budget).
* **drivers** rank lines by their effect on profit, so the summary can say "adverse by X, mostly because of Y".
* **budget files**: a budget is never in a trial balance, it comes from a finance team's spreadsheet. ``parse_budget_workbook``
  finds the header row and the name column in untidy real-world files and ``propose_matches`` suggests which of your
  lines each budget row belongs to. It only *proposes*; a person confirms.

All arithmetic is ``Decimal``. Nothing here calls an LLM and nothing needs ``yoraito_core``.
"""

from __future__ import annotations

import io
import re
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

INCOME, EXPENSE = "income", "expense"
DEFAULT_TOLERANCE_PCT = Decimal("5")
STATUSES = ("favourable", "adverse", "on_track", "unbudgeted")
_CENT = Decimal("0.01")


def to_decimal(value: Any, what: str = "amount") -> Decimal:
    if value is None or value == "":
        return Decimal(0)
    if isinstance(value, bool):
        raise ValueError(f"{what} must be a number, not {value!r}")
    if isinstance(value, Decimal):
        n = value
    else:
        try:
            n = Decimal(str(value).replace(",", "").strip())
        except (InvalidOperation, ValueError):
            raise ValueError(f"{what} must be a number, got {value!r}") from None
    if not n.is_finite():                                                  # "NaN" and "Infinity" are Decimals but not amounts
        raise ValueError(f"{what} must be a finite number, got {value!r}")
    return n


def q2(value: Decimal | None) -> Decimal | None:
    return None if value is None else value.quantize(_CENT)


def classify(section: str, actual: Any, budget: Any, tolerance_pct: Any = DEFAULT_TOLERANCE_PCT) -> str:
    """``favourable`` / ``adverse`` / ``on_track`` / ``unbudgeted`` for one line."""
    a, b, tol = to_decimal(actual), to_decimal(budget), to_decimal(tolerance_pct, "tolerance")
    if b == 0:
        return "on_track" if a == 0 else "unbudgeted"
    if abs(a - b) / abs(b) * 100 <= tol:
        return "on_track"
    favourable = a > b if section == INCOME else a < b
    return "favourable" if favourable else "adverse"


def profit_impact(section: str, variance: Decimal) -> Decimal:
    """What a variance does to profit: more income helps, more expense hurts."""
    return variance if section == INCOME else -variance


def _variance_pct(variance: Decimal, budget: Decimal) -> Decimal | None:
    return None if budget == 0 else q2(variance / abs(budget) * 100)


def _section_of(line: dict) -> str:
    section = str(line.get("section", "")).strip().lower()
    if section not in (INCOME, EXPENSE):
        raise ValueError(f"line {line.get('line')!r}: section must be 'income' or 'expense', got {line.get('section')!r}")
    return section


def _total(section: str, rows: list[dict], tolerance: Decimal) -> dict:
    actual = sum((r["actual"] for r in rows if r["section"] == section), Decimal(0))
    budget = sum((r["budget"] for r in rows if r["section"] == section), Decimal(0))
    return _summary(section, actual, budget, tolerance)


def _summary(section: str, actual: Decimal, budget: Decimal, tolerance: Decimal) -> dict:
    variance = actual - budget
    return {"actual": q2(actual), "budget": q2(budget), "variance": q2(variance), "variance_pct": _variance_pct(variance, budget),
            "status": classify(section, actual, budget, tolerance), "profit_impact": q2(profit_impact(section, variance))}


def budget_vs_actual(lines: Iterable[dict], tolerance_pct: Any = DEFAULT_TOLERANCE_PCT, top_n: int = 5) -> dict:
    """Variance per line, totals per section, net, counts by status and the lines that drive the result.

    ``lines``: ``[{"line", "section": "income"|"expense", "actual", "budget", "group"?}]``.
    """
    tol = to_decimal(tolerance_pct, "tolerance")
    if tol < 0:
        raise ValueError("tolerance must be zero or more")
    rows = []
    for ln in lines:
        section = _section_of(ln)
        actual, budget = to_decimal(ln.get("actual"), "actual"), to_decimal(ln.get("budget"), "budget")
        variance = actual - budget
        rows.append({
            "line": ln.get("line", ""), "group": ln.get("group", ""), "section": section,
            "actual": actual, "budget": budget, "variance": variance, "variance_pct": _variance_pct(variance, budget),
            "status": classify(section, actual, budget, tol), "profit_impact": profit_impact(section, variance),
        })
    income, expenses = _total(INCOME, rows, tol), _total(EXPENSE, rows, tol)
    net_actual = (income["actual"] or Decimal(0)) - (expenses["actual"] or Decimal(0))
    net_budget = (income["budget"] or Decimal(0)) - (expenses["budget"] or Decimal(0))
    net = _summary(INCOME, net_actual, net_budget, tol)           # profit above budget is favourable
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATUSES}
    drivers = [r for r in sorted(rows, key=lambda r: abs(r["profit_impact"]), reverse=True) if r["profit_impact"] != 0][:top_n]
    out_rows = [{**r, "actual": q2(r["actual"]), "budget": q2(r["budget"]), "variance": q2(r["variance"]),
                 "profit_impact": q2(r["profit_impact"])} for r in rows]
    return {"tolerance_pct": tol, "rows": out_rows, "income": income, "expenses": expenses, "net": net, "counts": counts,
            "drivers": [{**d, "actual": q2(d["actual"]), "budget": q2(d["budget"]), "variance": q2(d["variance"]),
                         "profit_impact": q2(d["profit_impact"])} for d in drivers]}


def aggregate_periods(lines: Iterable[dict], months: list[str]) -> list[dict]:
    """Sum chosen months of per-month figures into one actual and budget per line (month-to-date, quarter, YTD).

    A line carries ``"months": {"Apr-26": {"actual": 100, "budget": 90}, ...}``. Months a line has no figure for count as zero.
    """
    out = []
    for ln in lines:
        actual, budget = Decimal(0), Decimal(0)
        for m in months:
            cell = (ln.get("months") or {}).get(m) or {}
            actual += to_decimal(cell.get("actual"), f"{ln.get('line')} {m} actual")
            budget += to_decimal(cell.get("budget"), f"{ln.get('line')} {m} budget")
        out.append({k: v for k, v in ln.items() if k != "months"} | {"actual": actual, "budget": budget})
    return out


# -- budget files ----------------------------------------------------------------------------------------------

_MONTH_TOKEN = re.compile(r"[a-z]{3}[-'\s]?\d{2,4}", re.IGNORECASE)
_SECTION_MARKER = re.compile(r"[▶►]")
_SECTION_BOUNDARY = ("summary", "capital expenditure", "capex", "cash flow", "balance sheet")


def _month_label(cell) -> str | None:
    """The canonical month ("Apr-26") a header cell names, or None. A "Total 2026-27" or "Annual Budget 2026" heading is not a month."""
    from .trial_balance import normalize_month
    return None if cell is None else normalize_month(cell)


def _find_header_row(rows: list[tuple]) -> int:
    """Real budget files carry a title block above the table; the header is the first row with a month heading."""
    for i, row in enumerate(rows[:20]):
        if row and any(_month_label(c) for c in row[1:]):
            return i
    return 0


_CODE_CELL = re.compile(r"^\s*(\d{3,}\s*-?\s*[A-Za-z]?|n\s*[./]?\s*a\.?)\s*$", re.IGNORECASE)      # an account code stored as text ("70053 I", "NA") is not a name


def _name_column(rows: list[tuple], header_idx: int, before: int) -> int:
    """The line-name column is not always the first: a code/ID column may precede it. Pick the most text-like one."""
    if before <= 1:
        return 0
    data = rows[header_idx + 1:header_idx + 200]
    best, best_score = 0, -1.0
    for col in range(before):
        total = texty = 0
        for row in data:
            if col >= len(row) or row[col] is None or str(row[col]).strip() == "":
                continue
            total += 1
            texty += not isinstance(row[col], (int, float)) and not _CODE_CELL.match(str(row[col]))
        score = texty / total if total else 0.0
        if score > best_score:
            best, best_score = col, score
    return best


def _banner(row: tuple) -> str | None:
    for cell in row[:2]:
        if cell is not None and _SECTION_MARKER.search(str(cell)):
            return str(cell)
    return None


_KIND = {"budget": re.compile(r"\bbudget", re.IGNORECASE), "actual": re.compile(r"\bactuals?\b", re.IGNORECASE)}
_SUBTOTAL = re.compile(r"^sub[\s-]?totals?$", re.IGNORECASE)
_TAX_ROW = re.compile(r"^((current|income|deferred) tax|tax expense)$", re.IGNORECASE)


def kind_columns(rows: list[tuple], header_idx: int, kind: str) -> dict[int, str]:
    """``{column: month}`` of the "budget" or "actual" columns when each month spans several (Budget | Actual | Variance on the row below).

    A month heading holds until the next heading, so a "YTD" block after the last month is not taken for that month."""
    if header_idx + 1 >= len(rows):
        return {}
    out, month = {}, None
    header, sub = rows[header_idx], rows[header_idx + 1]
    for i, cell in enumerate(sub):
        head = header[i] if i < len(header) else None
        if head is not None and str(head).strip():
            month = _month_label(head)
        if month and cell is not None and _KIND[kind].search(str(cell)) and month not in out.values():
            out[i] = month
    return out


def _parse_sheet(rows: list[tuple]) -> list[dict]:
    if not rows:
        return []
    header_idx = _find_header_row(rows)
    header = rows[header_idx]
    labels = kind_columns(rows, header_idx, "budget") or {i: _month_label(c) for i, c in enumerate(header) if _month_label(c)}
    month_cols = list(labels)
    if not month_cols:
        return []
    name_col = _name_column(rows, header_idx, month_cols[0])
    merged: dict[str, dict[str, Decimal]] = {}
    codes: dict[str, list] = {}
    headings: dict[str, str] = {}
    waiting: list[str] = []                # lines since the last subtotal: the subtotal's label is their heading
    tax_only = False
    for row in rows[header_idx + 1:]:
        if not row:
            continue
        banner = _banner(row)
        if banner is not None:
            if any(k in banner.lower() for k in _SECTION_BOUNDARY):
                if "summary" not in banner.lower():
                    break                  # left the itemised P&L (capex, cash flow ...) for good
                tax_only = True            # a P&L summary repeats the lines above, but it is where the tax budget is
            if any(c is not None and _SUBTOTAL.match(str(c).strip()) for c in row[:name_col]):
                waiting.clear()
            continue
        if any(c is not None and _SUBTOTAL.match(str(c).strip()) for i, c in enumerate(row) if i != name_col):
            for n in waiting:
                headings.setdefault(n, str(row[name_col] or "").strip() if name_col < len(row) else "")
            waiting.clear()
            continue                       # an aggregate of the lines above it, not a line of its own
        if name_col >= len(row) or row[name_col] is None or not str(row[name_col]).strip():
            continue
        name = str(row[name_col]).strip()
        if tax_only and not _TAX_ROW.match(name):
            continue
        amounts = {}
        for i, label in labels.items():
            if i < len(row) and row[i] is not None:
                try:
                    amounts[label] = to_decimal(row[i])
                except ValueError:
                    continue
        if amounts:
            slot = merged.setdefault(name, {})
            for label, v in amounts.items():
                slot[label] = slot.get(label, Decimal(0)) + v       # one description repeated over several codes is one line
            codes.setdefault(name, []).extend(str(c).strip() for c in row[:name_col] if c is not None and str(c).strip())
            waiting.append(name)
    if any(n.lower() == "current tax" for n in merged):
        merged = {n: a for n, a in merged.items() if n.lower() != "tax expense"}       # the total of current and deferred tax
    credit = {n for n in merged if n.lower() == "deferred tax"}                         # the one budget line that is often a real negative (a credit) ...
    if any(v < 0 for n, a in merged.items() if n not in credit for v in a.values()):
        credit = set()                                                                  # ... unless this template enters its costs as negatives
    merged = {n: a if n in credit else {m: abs(v) for m, v in a.items()} for n, a in merged.items()}      # a budget is a magnitude
    return [{"line": name, "amounts": amounts, "codes": codes.get(name, []), "heading": headings.get(name, "")} for name, amounts in merged.items()]


def parse_budget_workbook(source: str | Path | bytes) -> list[dict]:
    """Read a budget workbook -> ``[{"line", "amounts": {month: Decimal}}]`` (raw, not yet matched to your lines).

    Tries every sheet and keeps the one that parses into the most lines, except that a sheet named "budget" wins when it
    is within 80% of the best (so last year's "Actual" tab is not mistaken for next year's budget).
    """
    import openpyxl

    handle = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    wb = openpyxl.load_workbook(handle, data_only=True, read_only=True)
    try:
        candidates, marked = [], []
        for name in wb.sheetnames:
            grid = list(wb[name].iter_rows(min_row=1, max_row=2000, max_col=100, values_only=True))
            parsed = _parse_sheet(grid)
            if parsed:
                candidates.append((name, parsed))
                if kind_columns(grid, _find_header_row(grid), "budget"):
                    marked.append((name, parsed))
    finally:
        wb.close()
    if not candidates:
        return []
    if marked:                              # a sheet that says which columns are the budget beats one that only has months (a trial balance)
        return max(marked, key=lambda nr: len(nr[1]))[1]
    longest = max(len(rows) for _, rows in candidates)
    named = [(n, r) for n, r in candidates if "budget" in n.lower() and len(r) >= longest * 0.8]
    return (max(named, key=lambda nr: len(nr[1])) if named else max(candidates, key=lambda nr: len(nr[1])))[1]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def propose_matches(budget_lines: Iterable[dict], actual_names: Iterable[str], cutoff: float = 0.6) -> list[dict]:
    """Suggest which of your lines each budget row belongs to: exact, then ignoring case/punctuation, then similar names.

    Returns ``[{"budget_line", "match", "confidence", "method"}]`` with ``method`` in exact / normalized / fuzzy / none.
    ``shared_with`` lists other budget rows aimed at the same line, whose figures would be added together.
    """
    names = list(actual_names)
    by_norm = {_norm(n): n for n in names}
    out = []
    for b in budget_lines:
        name = b["line"]
        if name in names:
            match, conf, method = name, 1.0, "exact"
        elif _norm(name) in by_norm:
            match, conf, method = by_norm[_norm(name)], 0.95, "normalized"
        else:
            scored = sorted(((SequenceMatcher(None, _norm(name), _norm(n)).ratio(), n) for n in names), reverse=True)
            if scored and scored[0][0] >= cutoff:
                match, conf, method = scored[0][1], round(scored[0][0], 2), "fuzzy"
            else:
                match, conf, method = None, 0.0, "none"
        out.append({"budget_line": name, "match": match, "confidence": conf, "method": method})
    for p in out:
        p["shared_with"] = [o["budget_line"] for o in out if o is not p and p["match"] and o["match"] == p["match"]]
    return out


def apply_budget(lines: Iterable[dict], budget_rows: Iterable[dict], confirmed: dict[str, str],
                 months: list[str] | None = None) -> list[dict]:
    """Fill each line's ``budget`` from the budget rows a person confirmed (``{budget_line: your_line}``).

    ``months`` limits which months count (default: all in the file). Rows aimed at the same line are added together.
    A line with no confirmed budget keeps whatever ``budget`` it already had.
    """
    totals: dict[str, Decimal] = {}
    for row in budget_rows:
        target = confirmed.get(row["line"])
        if not target:
            continue
        amounts = row["amounts"] if months is None else {m: v for m, v in row["amounts"].items() if m in months}
        totals[target] = totals.get(target, Decimal(0)) + sum((to_decimal(v) for v in amounts.values()), Decimal(0))
    return [dict(ln, budget=totals[ln["line"]]) if ln.get("line") in totals else dict(ln) for ln in lines]


def apply_budget_monthly(lines: Iterable[dict], budget_rows: Iterable[dict], confirmed: dict[str, str],
                         allowed_months: Iterable[str] | None = None) -> tuple[list[dict], list[str], list[str], list[str]]:
    """Fill the **per-month** budget of lines that carry monthly figures, from the budget rows a person confirmed.

    Month headings are matched to the lines' months after normalising both. Only months the report already has are filled
    (``allowed_months``): a 12-month budget loaded onto a 3-month report must not invent nine empty months. Budgets are *replaced*
    for the months the file covers (loading the same file twice does not double them); rows aimed at one line add together.
    Returns ``(lines, months_filled, headings_that_were_not_months, months_in_the_file_but_not_in_the_report)``.
    """
    import copy

    from .trial_balance import month_key, normalize_month

    out = copy.deepcopy(list(lines))
    index = {ln["line"]: ln for ln in out}
    allowed = {normalize_month(m) for m in allowed_months} if allowed_months is not None else None
    rows = [r for r in budget_rows if index.get(confirmed.get(r["line"], ""))]
    filled: set[str] = set()
    skipped: set[str] = set()
    ignored: set[str] = set()

    def usable(label):
        m = normalize_month(label)
        if not m:
            skipped.add(str(label))
            return None
        if allowed is not None and m not in allowed:
            ignored.add(m)
            return None
        return m

    for r in rows:                                                   # first clear what this file is about to set
        for label in r["amounts"]:
            m = usable(label)
            if m:
                index[confirmed[r["line"]]].setdefault("months", {}).setdefault(m, {"actual": 0, "budget": 0})["budget"] = 0
    for r in rows:
        ln = index[confirmed[r["line"]]]
        for label, v in r["amounts"].items():
            m = usable(label)
            if m:
                cell = ln["months"][m]
                cell["budget"] = to_decimal(cell.get("budget")) + to_decimal(v)
                filled.add(m)
    return out, sorted(filled, key=month_key), sorted(skipped), sorted(ignored, key=month_key)
