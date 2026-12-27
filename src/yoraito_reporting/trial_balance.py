"""Read a trial balance file: find the table, work out which column is what, and normalise every account to debit/credit.

Real trial balances are untidy: a title block above the table, a "Total" row below it, the columns in any order, debit and
credit in two columns or one signed column, balances written "1,200.00 Dr", negatives in brackets. Following reedai's
approach, the layout is read from the **header text** (never guessed from the numbers), the result reports which columns it
used so a person can see and trust it, and a file it cannot understand is refused with a clear reason rather than parsed
wrongly.

Supported shapes (CSV or Excel ``.xlsx``):

* ``Account | Debit | Credit``            (optional ``Code`` and ``Group`` columns)
* ``Account | Amount`` or ``Balance``     positive = debit, negative = credit, or written with a ``Dr`` / ``Cr`` suffix
* ``Account | Amount | Dr/Cr``            a separate side column

Where there are several debit/credit columns (opening, movement, closing) the "closing" ones are used.

Everything is ``Decimal``. Nothing here calls an LLM and nothing needs ``yoraito_core``.
"""

from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .budget import q2

MAX_HEADER_SCAN = 30
MAX_ROWS = 100_000                                                        # a trial balance has hundreds of rows; refuse a file that is clearly not one
_CENT = Decimal("0.01")

_NAME = {"account", "account name", "ledger", "ledger name", "particulars", "description", "name", "head", "gl account", "account title", "account description"}
_CODE = {"code", "account code", "a/c code", "ac code", "account no", "account number", "number", "gl code", "ledger code", "acct no", "acct code"}
_GROUP = {"group", "account group", "category", "type", "account type", "class", "classification", "parent", "ledger group", "primary group", "head group"}
_AMOUNT = {"amount", "balance", "closing balance", "net", "net balance", "closing", "closing bal", "net amount", "closing amount"}
_SIDE = {"dr/cr", "dr cr", "drcr", "balance type", "side", "dr or cr"}
_PERIOD = {"period", "accounting period", "fiscal period", "posting period", "month", "fiscal month", "acct period", "gl period"}
_TOTAL_ROW = re.compile(r"^\s*((grand|net)\s+)?totals?\b|^\s*sub[\s-]?totals?\b|^\s*difference\b|^\s*diff\b|^\s*(opening|closing)\s+balance\s*$|^\s*check\b", re.I)


class TrialBalanceError(ValueError):
    """A file that cannot be read as a trial balance (the message says why)."""


# -- periods --------------------------------------------------------------------------------------------------------

_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_FULL = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
# a month WORD is a full name, a three-letter abbreviation or "sept": never just any word that starts like one ("Mayfair")
_MONTH_WORD = {**{m: i for i, m in enumerate(_MONTHS)}, **{f: i for i, f in enumerate(_FULL)}, "sept": 8}


def _label(month_index: int, year: str) -> str:
    return f"{_MONTHS[month_index].capitalize()}-{year[-2:]}"


def normalize_month(label: Any) -> str | None:
    """``Aug 2026`` / ``august-26`` / ``2026-08`` / ``08/2026`` -> ``Aug-26``; None when it is not a month."""
    if hasattr(label, "strftime"):                                        # a real date cell in Excel
        return _label(label.month - 1, str(label.year))
    s = str(label or "").strip().lower().replace("'", " ").replace("_", " ")
    m = re.match(r"^([a-z]+)\.?[\s\-./,]*(\d{2}|\d{4})$", s)
    if m and m.group(1) in _MONTH_WORD:
        return _label(_MONTH_WORD[m.group(1)], m.group(2))
    m = re.match(r"^(\d{4})[\s\-./](\d{1,2})$", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return _label(int(m.group(2)) - 1, m.group(1))
    m = re.match(r"^(\d{1,2})[\s\-./](\d{4})$", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return _label(int(m.group(1)) - 1, m.group(2))
    return None


def month_key(label: str) -> tuple[int, int]:
    n = normalize_month(label)
    return (int(n[-2:]), _MONTHS.index(n[:3].lower())) if n else (9999, 99)


def guess_period(filename: str, grid: list[list]) -> str | None:
    """A month mentioned in the file name or the title rows above the table, normalised; else None.

    Handles "Aug-26", "August 2026", "as at August 31, 2026", "31-Aug-2026" and "2026-08". Prefers a four-digit year, and when a
    range is given ("01-Apr-2025 to 31-Mar-2026") the **last** month, because a trial balance is as at the end of its period.
    """
    text = " ".join([filename or ""] + [" ".join(str(c) for c in row if c not in (None, "")) for row in grid[:6]])
    found: list[tuple[int, int, str]] = []                                  # (four-digit year?, position, label)
    patterns = [(r"(?<![A-Za-z0-9])(\d{1,2})[\s\-/.]([A-Za-z]{3,9})\.?[\s\-/.,]*(\d{4}|\d{2})(?!\d)", (2, 3)),        # 31-Aug-2026
                (r"(?<![A-Za-z])([A-Za-z]{3,9})\.?[\s\-/.]*\d{1,2}(?:st|nd|rd|th)?,?[\s\-/.]+(\d{4})(?!\d)", (1, 2)),      # August 31, 2026
                (r"(?<![A-Za-z])([A-Za-z]{3,9})\.?[\s\-_.']*(\d{4}|\d{2})(?!\d)", (1, 2))]                                  # Aug-26, August 2026
    for pat, (wi, yi) in patterns:
        for m in re.finditer(pat, text):
            word, year = m.group(wi).lower(), m.group(yi)
            if word in _MONTH_WORD:
                found.append((int(len(year) == 4), m.start(), _label(_MONTH_WORD[word], year)))
    for m in re.finditer(r"(?<!\d)(20\d{2})[-_/.](0[1-9]|1[0-2])(?!\d)", text):
        found.append((1, m.start(), _label(int(m.group(2)) - 1, m.group(1))))
    return max(found)[2] if found else None


# -- reading the file ------------------------------------------------------------------------------------------------

def read_grid(content: bytes, filename: str = "") -> list[list]:
    """Rows of cells from a CSV or an Excel (.xlsx) file."""
    name = (filename or "").lower()
    if name.endswith(".xls") and not name.endswith(".xlsx"):
        raise TrialBalanceError("Old .xls files are not supported: save the file as .xlsx or .csv and upload that.")
    if content[:2] == b"PK" or name.endswith(".xlsx"):
        import openpyxl
        try:
            wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        except Exception as exc:
            raise TrialBalanceError(f"Could not open that as an Excel workbook: {exc}") from None
        try:
            sheets = []
            for n in wb.sheetnames:
                rows = []
                for r in wb[n].iter_rows(values_only=True):
                    rows.append(list(r))
                    if len(rows) > MAX_ROWS:
                        raise TrialBalanceError(f"Sheet '{n}' has more than {MAX_ROWS:,} rows: that is not a trial balance.")
                sheets.append((n, rows))
        finally:
            wb.close()
        sheets = [(n, g) for n, g in sheets if any(any(c not in (None, "") for c in r) for r in g)]
        if not sheets:
            raise TrialBalanceError("The workbook has no data.")
        named = [s for s in sheets if re.search(r"trial|\btb\b", s[0], re.I)]
        return (named or [max(sheets, key=lambda s: len(s[1]))])[0][1]
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = []
    for r in csv.reader(io.StringIO(text), dialect):
        rows.append(list(r))
        if len(rows) > MAX_ROWS:
            raise TrialBalanceError(f"The file has more than {MAX_ROWS:,} rows: that is not a trial balance.")
    return rows


# -- amounts ---------------------------------------------------------------------------------------------------------

def parse_amount(cell: Any) -> tuple[Decimal, str | None]:
    """A cell -> (number, side) where side is 'dr' / 'cr' when the text says so ("1,200.00 Dr"), else None."""
    if cell is None or cell == "":
        return Decimal(0), None
    if isinstance(cell, bool):
        raise ValueError(f"{cell!r} is not a number")
    if isinstance(cell, (int, float, Decimal)):
        n = Decimal(str(cell))
        if not n.is_finite():
            raise ValueError(f"{cell!r} is not a number")
        return n, None
    s = str(cell).strip().replace(" ", " ")
    if s in ("-", "--", "—", "nil", "Nil", "NIL"):
        return Decimal(0), None
    side = None
    m = re.search(r"\b(dr|cr)\.?\s*$", s, re.I)
    if m:
        side, s = m.group(1).lower(), s[:m.start()].strip()
    negative = s.startswith("(") and s.endswith(")")
    s = re.sub(r"[(),\s$€£₹]|rs\.?|inr|usd", "", s, flags=re.I)
    if s.endswith("-"):
        negative, s = True, s[:-1]
    try:
        n = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"{cell!r} is not a number") from None
    if not n.is_finite():                                                  # "NaN" and "Infinity" parse as Decimals but are not amounts
        raise ValueError(f"{cell!r} is not a number")
    return (-n if negative else n), side


# -- layout ----------------------------------------------------------------------------------------------------------

def _norm_header(cell: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9/ ]", " ", str(cell or "").lower())).strip()


def _role(header: str) -> str | None:
    if not header:
        return None
    if header in _SIDE:
        return "side"
    if header in _NAME:
        return "name"
    if header in _CODE:
        return "code"
    if header in _GROUP:
        return "group"
    if header in _AMOUNT:
        return "amount"
    if header in _PERIOD:
        return "period"
    if header in ("dr", "debit", "debits") or "debit" in header:
        return "debit"
    if header in ("cr", "credit", "credits") or "credit" in header:
        return "credit"
    # ledger exports name their columns more loosely: ACCTDESCR, "Account Desc", POSTED_TOTAL_AMT, "Transaction Amount"
    if re.search(r"^(acct|account|ledger|gl)\s?(descr|desc|description|name|title)", header):
        return "name"
    if re.search(r"\b(amount|amt)$", header) and not re.search(r"budget|plan|forecast|encumb", header):
        return "amount"
    return None


def _pick_name(grid: list[list], header_row: int, candidates: list[int]) -> tuple[int, int | None]:
    """(name column, code column or None) when more than one header reads as the account name ("LEDGER" and "ACCOUNT" and "ACCTDESCR"
    in a ledger export). The name is the column with the most different **words** under it: "ACTUALS" on every row is the ledger's type,
    and a column of numbers (101000, 511110) is the account code."""
    body = grid[header_row:header_row + 2000]
    def stats(j: int) -> tuple[int, int]:
        vals = [str(r[j]).strip() for r in body if j < len(r) and r[j] not in (None, "") and str(r[j]).strip()]
        words = {v for v in vals if not re.fullmatch(r"[\d.\-\s]+", v)}
        return len(words), len(set(vals))
    name = max(candidates, key=lambda j: (stats(j)[0], -candidates.index(j)))
    numeric = [j for j in candidates if j != name and stats(j)[0] == 0 and stats(j)[1] > 1]
    return name, (numeric[0] if numeric else None)


def detect_layout(grid: list[list]) -> dict:
    """Find the header row and the column for each role. Raises ``TrialBalanceError`` when it cannot."""
    for i, row in enumerate(grid[:MAX_HEADER_SCAN]):
        found: dict[str, list[int]] = {}
        for j, cell in enumerate(row):
            r = _role(_norm_header(cell))
            if r:
                found.setdefault(r, []).append(j)
        has_values = ("debit" in found and "credit" in found) or "amount" in found
        if "name" in found and has_values:
            def pick(role: str) -> int | None:
                cols = found.get(role)
                if not cols:
                    return None
                closing = [c for c in cols if re.search(r"closing|ending|end|bal", _norm_header(row[c]))]
                return (closing or cols)[-1] if role in ("debit", "credit", "amount") and len(cols) > 1 else cols[0]
            cols = {role: pick(role) for role in ("name", "code", "group", "debit", "credit", "amount", "side", "period")}
            if len(found["name"]) > 1:
                cols["name"], code = _pick_name(grid, i + 1, found["name"])
                if cols.get("code") is None and code is not None:
                    cols["code"] = code
            cols = {k: v for k, v in cols.items() if v is not None}
            mode = "debit_credit" if "debit" in cols and "credit" in cols else ("amount_side" if "side" in cols else "amount")
            notes = [f"{role} columns were found more than once; used '{row[cols[role]]}'" for role in ("debit", "credit", "amount") if len(found.get(role, [])) > 1]
            return {"header_row": i + 1, "columns": cols, "headers": {k: str(row[v]).strip() for k, v in cols.items()}, "mode": mode, "notes": notes}
    raise TrialBalanceError("Could not find the table. The file needs a header row naming the account (Account, Ledger, Particulars ...) and either "
                            "Debit and Credit columns or a single Amount / Balance column. Download the template on this page to see the layout.")


# -- parsing ---------------------------------------------------------------------------------------------------------

def _cell(row: list, idx: int | None) -> Any:
    return row[idx] if idx is not None and idx < len(row) else None


def find_rollups(accounts: list[dict]) -> list[int]:
    """Indexes of rows that look like group subtotals: one whose debit and credit equal the sum of the 2-25 rows listed right after it.

    Rows already identified are left out of later sums, so a subtotal of subtotals is found too. This only *finds candidates*;
    ``parse_trial_balance`` strips them only when doing so is what makes the file balance.
    """
    gone: set[int] = set()
    changed = True
    while changed:
        changed = False
        live = [i for i in range(len(accounts)) if i not in gone]
        for pos, i in enumerate(live):
            a = accounts[i]
            for k in range(2, min(25, len(live) - pos - 1) + 1):
                kids = [accounts[j] for j in live[pos + 1:pos + 1 + k]]
                if a["debit"] == sum((x["debit"] for x in kids), Decimal(0)) and a["credit"] == sum((x["credit"] for x in kids), Decimal(0)):
                    gone.add(i)
                    changed = True
                    break
            if changed:
                break
    return sorted(gone)


def parse_trial_balance(grid: list[list], layout: dict | None = None, strip_rollups: bool = True) -> dict:
    """Accounts with debit and credit, the layout used, totals and any warnings."""
    layout = layout or detect_layout(grid)
    cols, mode = layout["columns"], layout["mode"]
    accounts, warnings, skipped = [], [], []
    for n, row in enumerate(grid[layout["header_row"]:], layout["header_row"] + 1):
        name = re.sub(r"\s+", " ", str(_cell(row, cols["name"]) or "")).strip()
        if not name:
            continue
        if _TOTAL_ROW.match(name):
            skipped.append(name)
            continue
        try:
            if mode == "debit_credit":
                dr, _ = parse_amount(_cell(row, cols["debit"]))
                cr, _ = parse_amount(_cell(row, cols["credit"]))
            else:
                amount, side = parse_amount(_cell(row, cols["amount"]))
                if mode == "amount_side":
                    s = str(_cell(row, cols["side"]) or "").strip().lower()
                    side = "dr" if s.startswith("d") else "cr" if s.startswith("c") else side
                if side == "cr":
                    dr, cr = Decimal(0), abs(amount)
                elif side == "dr":
                    dr, cr = abs(amount), Decimal(0)
                else:
                    dr, cr = (amount, Decimal(0)) if amount >= 0 else (Decimal(0), -amount)
        except ValueError as exc:
            warnings.append(f"Row {n} ({name}): {exc}; skipped.")
            continue
        if dr == 0 and cr == 0:
            continue
        code = _cell(row, cols.get("code"))
        accounts.append({"code": ("" if code is None else (str(int(code)) if isinstance(code, float) and code == int(code) else str(code))).strip(),
                         "name": name, "group": re.sub(r"\s+", " ", str(_cell(row, cols.get("group")) or "")).strip(), "debit": dr, "credit": cr})
    if not accounts:
        raise TrialBalanceError("The table was found but it has no accounts with a balance.")
    # a ledger export lists each posting: the same code and name on many rows. A trial balance never lists one account code twice, so
    # those rows are one account, netted (left as separate debit and credit lines, cash would show on both sides of a gross balance sheet)
    keyed: dict[tuple[str, str], dict] = {}
    for a in accounts:
        if a["code"]:
            k = (a["code"], a["name"].lower())
            if k in keyed:
                keyed[k]["_rows"] += 1
                keyed[k]["debit"] += a["debit"]
                keyed[k]["credit"] += a["credit"]
                continue
            keyed[k] = a
            a["_rows"] = 1
    if any(a.get("_rows", 1) > 1 for a in accounts):
        before = len(accounts)
        merged = []
        for a in accounts:
            if a.get("_rows", 1) > 1:
                net = a["debit"] - a["credit"]
                a["debit"], a["credit"] = (q2(net), Decimal(0)) if net >= 0 else (Decimal(0), q2(-net))
            if a.get("_rows") or not a["code"]:
                merged.append(a)
        accounts = [{k: v for k, v in a.items() if k != "_rows"} for a in merged if a["debit"] or a["credit"]]
        warnings.append(f"{before:,} rows were combined into {len(accounts):,} accounts because rows with the same account code and name are one account "
                        "(this looks like a ledger export of postings rather than a trial balance). Each account shows its net balance.")
    else:
        for a in accounts:
            a.pop("_rows", None)
    removed: list[str] = []
    tol = Decimal("0.5")
    dr0, cr0 = sum((a["debit"] for a in accounts), Decimal(0)), sum((a["credit"] for a in accounts), Decimal(0))
    if strip_rollups and abs(dr0 - cr0) > tol:                              # only when the file does not balance as it stands
        idx = find_rollups(accounts)
        if idx:
            kept = [a for i, a in enumerate(accounts) if i not in set(idx)]
            if abs(sum((a["debit"] for a in kept), Decimal(0)) - sum((a["credit"] for a in kept), Decimal(0))) <= tol:     # ...and removing them fixes it
                removed = [accounts[i]["name"] for i in idx]
                accounts = kept
                warnings.append(f"{len(removed)} subtotal row(s) were removed because each equals the sum of the rows listed below it and the file only balances without them: "
                                f"{', '.join(removed[:6])}{' ...' if len(removed) > 6 else ''}. If one of these is a real ledger, upload the file without the group rows.")
            else:
                warnings.append(f"{len(idx)} row(s) look like group subtotals ({', '.join(accounts[i]['name'] for i in idx[:4])}) but removing them does not make the file balance, so they were kept.")
    counts: dict[str, int] = {}
    for a in accounts:
        counts[a["name"].lower()] = counts.get(a["name"].lower(), 0) + 1
    dupes = sorted(k for k, v in counts.items() if v > 1)
    if dupes:
        warnings.append(f"{len(dupes)} account name(s) appear more than once and are mapped together: {', '.join(dupes[:4])}.")
    if cols.get("period") is not None:                                     # a ledger export of a quarter is several months added together
        def _p(v: Any) -> str:
            t = str(v).strip()
            return str(int(Decimal(t))) if re.fullmatch(r"-?\d+(\.0+)?", t) else t
        periods = sorted({_p(_cell(r, cols["period"])) for r in grid[layout["header_row"]:] if _cell(r, cols["period"]) not in (None, "") and str(_cell(r, cols["period"])).strip()},
                         key=lambda t: (len(t), t))
        if len(periods) > 1:
            warnings.append(f"This file covers {len(periods)} periods in column '{layout['headers'].get('period')}' ({', '.join(periods[:6])}{' ...' if len(periods) > 6 else ''}) "
                            "and their amounts were added together. A trial balance is for one period: upload each period on its own, unless this is meant as one total.")
    debit, credit = sum((a["debit"] for a in accounts), Decimal(0)), sum((a["credit"] for a in accounts), Decimal(0))
    diff = debit - credit
    if abs(diff) > Decimal("0.5"):
        warnings.append(f"The trial balance does not balance: debit {debit:,.2f} against credit {credit:,.2f} (out by {abs(diff):,.2f}). "
                        "Check for a missing row or a group/rollup row.")
    return {"accounts": accounts, "layout": layout, "skipped": skipped + removed, "removed_rollups": removed, "warnings": warnings,
            "totals": {"debit": q2(debit), "credit": q2(credit), "difference": q2(diff), "accounts": len(accounts), "balanced": abs(diff) <= Decimal("0.5")}}


# -- a sample file (so the flow can be tried without one) --------------------------------------------------------------

_SAMPLE_SCALE = {"jun-26": Decimal("0.94"), "jul-26": Decimal("0.97"), "aug-26": Decimal("1.00")}


def sample_trial_balance_csv(period: str = "Aug-26") -> str:
    """A balanced sample trial balance for one month, with a title block, a total row and a few accounts that need a human decision."""
    scale = _SAMPLE_SCALE.get(normalize_month(period) and normalize_month(period).lower(), Decimal("1.00"))
    r = lambda v: (Decimal(v) * scale).quantize(_CENT)  # noqa: E731
    income = [("4000", "Product sales", "Sales Accounts", r(131000)), ("4010", "Services revenue", "Sales Accounts", r(39000)), ("4900", "Interest received", "Indirect Income", r(1800))]
    expense = [("5000", "Purchases - goods for resale", "Direct Expenses", r(68000)), ("6000", "Salaries and wages", "Indirect Expenses", r(53500)), ("6010", "Contractor fees", "Indirect Expenses", r(4500)),
               ("6100", "Advertising and marketing", "Indirect Expenses", r(14800)), ("6110", "Trade shows and events", "Indirect Expenses", r(1500)), ("6200", "Office rent", "Indirect Expenses", r(7000)),
               ("6210", "Electricity and water", "Indirect Expenses", r(1300)), ("6300", "Software subscriptions", "Indirect Expenses", r(3300)), ("6400", "Travel and conveyance", "Indirect Expenses", r(9500)),
               ("6500", "Legal and professional fees", "Indirect Expenses", r(2300)), ("6900", "Sundry ledger X", "Indirect Expenses", r(4200))]
    receivable, inventory, equipment = r(48000), r(26000), r(62000)
    payable, gst, loan, capital, retained = r(31000), r(9400), r(40000), Decimal("100000.00"), r(42000)
    credits_other = payable + gst + loan + capital + retained + sum(v for *_, v in income)
    debits_other = receivable + inventory + equipment + sum(v for *_, v in expense)
    cash = credits_other - debits_other                                    # the plug that makes the trial balance balance
    rows = [("1000", "Cash at bank", "Current Assets", cash, None), ("1100", "Accounts receivable", "Current Assets", receivable, None), ("1200", "Inventory", "Current Assets", inventory, None),
            ("1500", "Office equipment", "Fixed Assets", equipment, None), ("2000", "Accounts payable", "Current Liabilities", None, payable), ("2100", "GST payable", "Duties & Taxes", None, gst),
            ("2500", "Bank loan", "Loans", None, loan), ("3000", "Share capital", "Capital Account", None, capital), ("3100", "Retained earnings", "Reserves", None, retained)]
    rows += [(c, n, g, None, v) for c, n, g, v in income] + [(c, n, g, v, None) for c, n, g, v in expense]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Demo Co"])
    w.writerow([f"Trial balance for {normalize_month(period) or period}"])
    w.writerow([])
    w.writerow(["Account Code", "Account Name", "Group", "Debit", "Credit"])
    total_dr = total_cr = Decimal(0)
    for code, name, group, dr, cr in sorted(rows, key=lambda x: x[0]):
        w.writerow([code, name, group, f"{dr:,.2f}" if dr is not None else "", f"{cr:,.2f}" if cr is not None else ""])
        total_dr += dr or 0
        total_cr += cr or 0
    w.writerow(["", "Total", "", f"{total_dr:,.2f}", f"{total_cr:,.2f}"])
    return out.getvalue()


def read_file(path: str | Path) -> dict:
    """Convenience: parse a file on disk."""
    p = Path(path)
    return parse_trial_balance(read_grid(p.read_bytes(), p.name))
