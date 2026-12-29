"""Read a Tally-style trial balance: several months side by side, a header split over three rows, and nested groups.

What Tally (and most Indian accounting packages) export is not one flat table:

* one file holds **many months**, each a Debit/Credit pair, with a date range or month name above the pair
  (``1-Apr-26 to 30-Apr-26``) and a ``Closing Balance`` label above that;
* the header is split: ``Particulars`` on one row, ``Debit`` / ``Credit`` two rows lower;
* group rows (``Current Liabilities``, ``Duties & Taxes`` ...) carry their own debit and credit totals above the ledgers they contain,
  nested several levels deep, and the indentation in the file does not reliably say who belongs to whom;
* ledger names carry junk (``_x000D_`` line-break escapes, doubled spaces).

The reliable signal is arithmetic: a group row's debit and credit equal the sums of the rows it contains. That is checked in **every
month at once**, which makes a false match very unlikely, and from it the nesting is rebuilt so each ledger knows its path
(``Current Liabilities > Duties & Taxes > GST``). The path is a better hint for where a ledger belongs than its name alone.

Pure Python, ``Decimal``, no LLM, nothing from ``yoraito_core``.
"""

from __future__ import annotations

import io
import re
from decimal import Decimal
from typing import Any

from .budget import q2
from .trial_balance import MAX_ROWS, TrialBalanceError, _TOTAL_ROW, _label, _MONTH_WORD, month_key, normalize_month, parse_amount

_GRAND_TOTAL = re.compile(r"^\s*(grand\s+totals?\b|totals?\s*:?\s*$)", re.IGNORECASE)          # a plain "Total" too: only a balanced one ends the table
MAX_HEADER_ROWS = 30
TOLERANCE = Decimal("0.01")
_DEBIT, _CREDIT = {"debit", "dr", "dr."}, {"credit", "cr", "cr."}
_NAME_HEADERS = {"particulars", "ledger", "ledger name", "account", "account name", "name", "description", "head"}
_CODE_HEADERS = {"codes", "code", "gl code", "ledger code", "mis code", "mapping", "mis line"}
_DATE = r"(\d{1,2})[\s\-/.]([A-Za-z]{3,9})[\s\-/.,]*(\d{2,4})"
_RANGE = re.compile(_DATE + r"\s*(?:to|-|–|—)\s*" + _DATE, re.IGNORECASE)
_MONTH_YEAR = re.compile(r"([A-Za-z]{3,9})[\s\-/.,']*(\d{4}|\d{2})\b")


def clean_name(value: Any) -> str:
    """A ledger name without export junk: ``_x000D_`` escapes, line breaks, doubled spaces."""
    text = re.sub(r"_x000[dD]_|_x000[aA]_", " ", str(value if value is not None else ""))
    return re.sub(r"\s+", " ", text).strip()


def _period_from_text(text: str) -> str | None:
    """``1-Apr-26 to 30-Apr-26`` -> Apr-26 (the end of the range); ``Apr 26`` / ``April 2026`` -> Apr-26."""
    m = _RANGE.search(text)
    if m:
        word, year = m.group(5).lower(), m.group(6)
        if word in _MONTH_WORD:
            return _label(_MONTH_WORD[word], year if len(year) == 4 else "20" + year)
    m = _MONTH_YEAR.search(text)
    if m and m.group(1).lower() in _MONTH_WORD:
        year = m.group(2)
        return _label(_MONTH_WORD[m.group(1).lower()], year if len(year) == 4 else "20" + year)
    return normalize_month(text)


MAX_COLS = 80


def read_sheets(content: bytes, filename: str = "") -> list[tuple[str, list[list]]]:
    """Every sheet that could be a trial balance, as ``(name, rows)``. Only the first ``MAX_COLS`` columns are read: some workbooks declare thousands of empty ones."""
    if not (content[:2] == b"PK" or (filename or "").lower().endswith(".xlsx")):
        raise TrialBalanceError("A Tally multi-month trial balance is an Excel (.xlsx) file.")
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception as exc:
        raise TrialBalanceError(f"Could not open that as an Excel workbook: {exc}") from None
    out = []
    try:
        for name in wb.sheetnames:
            if len(wb.sheetnames) > 1 and not re.search(r"trial|\btb\b|ledger|balance", name, re.I):
                continue
            rows = []
            for r in wb[name].iter_rows(values_only=True, max_col=MAX_COLS):
                rows.append(list(r))
                if len(rows) > MAX_ROWS:
                    raise TrialBalanceError(f"Sheet '{name}' has more than {MAX_ROWS:,} rows: that is not a trial balance.")
            if any(any(c not in (None, "") for c in r) for r in rows):
                out.append((name, rows))
    finally:
        wb.close()
    if not out:
        raise TrialBalanceError("The workbook has no trial-balance sheet. Name the sheet 'Trial Balance' or 'TB'.")
    return out


def detect(grid: list[list]) -> dict | None:
    """Find the name column and each month's Debit/Credit pair. ``None`` when this is not a multi-month layout."""
    for i, row in enumerate(grid[:MAX_HEADER_ROWS]):
        texts = [str(c or "").strip().lower() for c in row]
        pairs = [j for j in range(len(texts) - 1) if texts[j] in _DEBIT and texts[j + 1] in _CREDIT]
        if not pairs:
            continue
        name_col = None
        for r in range(max(0, i - 8), i + 1):
            for j, c in enumerate(grid[r]):
                if str(c or "").strip().lower() in _NAME_HEADERS:
                    name_col = j
                    break
            if name_col is not None:
                break
        if name_col is None:
            name_col = 0
        code_col = None                                                       # the accountant's own column: a GL code or the MIS line a ledger belongs to
        for r in range(max(0, i - 8), i + 1):
            for j, c in enumerate(grid[r]):
                if j != name_col and str(c or "").strip().lower() in _CODE_HEADERS:
                    code_col = j
                    break
            if code_col is not None:
                break
        blocks = []
        for j in pairs:
            above = [str(grid[r][j]).strip() for r in range(max(0, i - 8), i) if j < len(grid[r]) and grid[r][j] not in (None, "")]
            period = next((p for p in (_period_from_text(t) for t in reversed(above)) if p), None)
            if not period and any(hasattr(grid[r][j], "strftime") for r in range(max(0, i - 8), i) if j < len(grid[r])):
                period = next(normalize_month(grid[r][j]) for r in range(max(0, i - 8), i) if j < len(grid[r]) and hasattr(grid[r][j], "strftime"))
            joined = " ".join(above).lower()
            blocks.append({"debit_col": j, "credit_col": j + 1, "period": period, "kind": "closing" if "closing" in joined else "opening" if "opening" in joined else "movement" if re.search(r"transaction|movement|during", joined) else "plain"})
        if any(b["period"] for b in blocks) and (len(blocks) > 1 or blocks[0]["period"]):
            return {"header_row": i + 1, "name_col": name_col, "code_col": code_col, "blocks": blocks}
    return None


def _pick_blocks(blocks: list[dict]) -> tuple[list[dict], list[str]]:
    """One block per month, and warnings. With opening / movement / closing the closing block is used.

    Two column pairs labelled the same month (a typo in the export) are not merged or dropped: the repeated one is read as the month
    that follows the pair before it, and the correction is reported so a person can confirm it.
    """
    warnings: list[str] = []
    ordered = sorted((b for b in blocks if b["period"]), key=lambda b: b["debit_col"])
    if any(b["kind"] == "closing" for b in ordered):
        ordered = [b for b in ordered if b["kind"] == "closing"]
    result: list[dict] = []
    seen: set[str] = set()
    for b in ordered:
        period = b["period"]
        if period in seen:
            yy, mi = month_key(result[-1]["period"])
            nxt = _label((mi + 1) % 12, str(2000 + yy + (1 if mi == 11 else 0)))
            if nxt in seen:
                raise TrialBalanceError(f"Two column pairs are both labelled {period} and the months cannot be told apart. Fix the heading in the file and upload again.")
            warnings.append(f"Columns {_col(b['debit_col'])}:{_col(b['credit_col'])} are labelled {period}, the same as the pair before them. They were read as {nxt}: check this is right.")
            period = nxt
        seen.add(period)
        result.append({**b, "period": period})
    return result, warnings


def _col(index: int) -> str:
    out, n = "", index + 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def _dec(cell: Any) -> Decimal:
    if cell is None or cell == "":
        return Decimal(0)
    if isinstance(cell, bool):
        raise ValueError("not a number")
    if isinstance(cell, (int, float)):
        d = Decimal(str(cell))
        if not d.is_finite():
            raise ValueError("not a finite number")
        return d
    amount, _ = parse_amount(cell)
    return amount


MATCH_SHARE = 0.6


def _closes_the_table(dr: list[Decimal], cr: list[Decimal]) -> bool:
    """Is this Grand Total the end of a whole trial balance? Its debits equal its credits (within 0.1%, a hand-edited file is a little
    out) in most of the months it has figures for. The total of one section only (expenses, say) does not, so reading goes on after it."""
    live = [(d, c) for d, c in zip(dr, cr) if d or c]
    even = sum(1 for d, c in live if abs(d - c) <= max(Decimal("0.5"), max(d, c) / 1000))
    return bool(live) and even * 2 > len(live)


def _stale_totals(rows: list[dict], spans: dict[int, int], groups: list[int], n: int) -> dict[int, list[tuple[int, Decimal]]]:
    """``{group index: [(month index, difference)]}`` for the groups whose own total is not the sum of the ledgers finally placed under them."""
    off: dict[int, list[tuple[int, Decimal]]] = {}
    for i in groups:
        leaves = [j for j in range(i + 1, spans[i] + 1) if j not in spans]
        for p in range(n):
            if not (rows[i]["dr"][p] or rows[i]["cr"][p]):
                continue
            gap = max(abs(sum((rows[j][side][p] for j in leaves), Decimal(0)) - rows[i][side][p]) for side in ("dr", "cr"))
            if gap > TOLERANCE:
                off.setdefault(i, []).append((p, gap))
    return off


def _hierarchy(rows: list[dict], n_periods: int) -> tuple[dict[int, int], dict[int, list[tuple[int, Decimal]]]]:
    """``{group row index: last row index it contains}`` found by arithmetic across the months, smallest groups first.

    A group is a row whose debit and credit equal the sums of the rows after it. It must hold in most of the months in which the row
    has a balance (not all: a file that somebody has touched by hand has a month where a total is stale), and the months where it does
    not hold are returned as ``{group index: [(month index, difference)]}`` so they can be reported. Ledger figures are always the ones used.
    """
    live = list(range(len(rows)))
    spans: dict[int, int] = {}
    off: dict[int, list[tuple[int, Decimal]]] = {}
    nz = [[bool(rows[i]["dr"][p] or rows[i]["cr"][p]) for p in range(n_periods)] for i in range(len(rows))]
    while True:
        best = None
        for pos, i in enumerate(live):
            periods = [p for p in range(n_periods) if nz[i][p]]
            if not periods:
                continue
            need = max(1, -(-int(MATCH_SHARE * 100) * len(periods) // 100))
            acc_dr, acc_cr = [Decimal(0)] * n_periods, [Decimal(0)] * n_periods
            kids = 0                                                                                   # rows so far with a balance in any month: a blank ledger in between is not a second child
            filled = [0] * n_periods                                                                   # how many of the rows so far have a balance, per month
            mine = None
            for k in range(1, len(live) - pos):
                j = live[pos + k]
                kids += any(nz[j])
                acc_dr = [a + b for a, b in zip(acc_dr, rows[j]["dr"])]
                acc_cr = [a + b for a, b in zip(acc_cr, rows[j]["cr"])]
                filled = [f + (1 if (rows[j]["dr"][p] or rows[j]["cr"][p]) else 0) for p, f in enumerate(filled)]
                ok = [p for p in periods if abs(acc_dr[p] - rows[i]["dr"][p]) <= TOLERANCE and abs(acc_cr[p] - rows[i]["cr"][p]) <= TOLERANCE]
                steady = len(ok) >= need and (len(ok) >= 2 or len(periods) == 1) and (kids >= 2 or (len(ok) == len(periods) and (len(periods) >= 2 or n_periods == 1)))    # one child: must hold in every month, and in at least two (a ledger equal to its neighbour in one month is not a group)
                strong = any(filled[p] >= 3 for p in ok)                                                                  # three or more ledgers with a balance adding up exactly is not a coincidence
                sibling = k == 1 and bool(re.match(r"\d{4,6}", rows[i]["name"])) and bool(re.match(r"\d{4,6}", rows[j]["name"]))      # two ledgers that both start with a GL code are neighbours, not parent and child
                if (steady and not sibling) or strong:
                    key = (len(ok), -k)                                    # hold in as many months as possible; of equals, take the shorter group
                    if mine is None or key > mine[0]:
                        mine = (key, k, live[pos + k], [(p, max(abs(acc_dr[p] - rows[i]["dr"][p]), abs(acc_cr[p] - rows[i]["cr"][p]))) for p in periods if p not in ok])
                if not any(acc_dr[p] <= rows[i]["dr"][p] + TOLERANCE and acc_cr[p] <= rows[i]["cr"][p] + TOLERANCE for p in periods):
                    break                                                  # balances never go down, so once the rows have overshot the group in every month no longer span can match
            if mine is not None and (best is None or mine[1] < best[0]):
                best = (mine[1], i, mine[2], mine[3])
        if best is None:
            return spans, off
        _, i, end, bad = best
        spans[i] = end
        if bad:
            off[i] = bad
        live.remove(i)                                                         # its ledgers stay live so an outer group can still add up to them


def bold_rows(content: bytes, sheet_name: str, name_col: int) -> set[int]:
    """1-based numbers of rows whose name cell is bold. Best effort: an empty set when the file cannot be read this way."""
    import xml.etree.ElementTree as ET
    import zipfile
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    try:
        z = zipfile.ZipFile(io.BytesIO(content))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rid = next(sh.get("{%s}id" % ns["r"]) for sh in wb.find("m:sheets", ns) if sh.get("name") == sheet_name)
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == rid)
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        styles = ET.fromstring(z.read("xl/styles.xml"))
        fonts = [f.find("m:b", ns) is not None and f.find("m:b", ns).get("val", "1") not in ("0", "false") for f in styles.find("m:fonts", ns)]
        xf_bold = [fonts[int(x.get("fontId", 0))] if int(x.get("fontId", 0)) < len(fonts) else False for x in styles.find("m:cellXfs", ns)]
        letter = _col(name_col)
        out: set[int] = set()
        for _, el in ET.iterparse(io.BytesIO(z.read(path))):
            if el.tag.endswith("}c"):
                ref = el.get("r", "")
                m = re.match(r"([A-Z]+)(\d+)$", ref)
                if m and m.group(1) == letter and int(el.get("s", 0)) < len(xf_bold) and xf_bold[int(el.get("s", 0))]:
                    out.add(int(m.group(2)))
                el.clear()
        return out
    except Exception:
        return set()


def _imbalance(rows: list[dict], leaves: list[int], n: int) -> Decimal:
    """Total, over all months, of how far debits are from credits in the rows treated as ledgers."""
    return sum((abs(sum((rows[i]["dr"][p] for i in leaves), Decimal(0)) - sum((rows[i]["cr"][p] for i in leaves), Decimal(0))) for p in range(n)), Decimal(0))


def _settle_by_balance(rows: list[dict], spans: dict[int, int], off: dict, bold: set[int], n: int) -> tuple[dict[int, int], list[str]]:
    """When the ledgers found so far do not balance, try the rows that are in doubt as group or as ledger and keep the choice that balances best.

    In doubt: a bold row that was taken for a ledger (a group heading whose own total does not add up, e.g. because a ledger under it was
    edited by hand), and a row taken for a group although its total failed in some month. A real trial balance balances in every month, so
    that is the arbiter; the choice is reported so a person can see it. Working in whole cents, each candidate is a fixed change to the
    month-by-month imbalance, so all the combinations are cheap to try.
    """
    notes: list[str] = []
    cents = lambda v: int((v * 100).to_integral_value())                             # noqa: E731
    net = [[cents(r["dr"][p] - r["cr"][p]) for p in range(n)] for r in rows]
    base = [sum(net[i][p] for i in range(len(rows)) if i not in spans) for p in range(n)]
    if sum(abs(b) for b in base) <= 50 * n:
        return spans, notes
    bold_idx = [i for i, r in enumerate(rows) if r["row"] in bold]
    end_of_block = {i: (bold_idx[k + 1] - 1 if k + 1 < len(bold_idx) else len(rows) - 1) for k, i in enumerate(bold_idx)}
    cands = [("demote", i) for i in bold_idx if i not in spans and i < len(rows) - 1 and end_of_block[i] > i] + [("promote", i) for i in off if i in spans]
    cands = cands[:14]
    delta = [[(-net[i][p] if kind == "demote" else net[i][p]) for p in range(n)] for kind, i in cands]    # leaving a ledger out removes its figure; reading a group as a ledger adds it
    best_score, best_mask, best_count = sum(abs(b) for b in base), 0, 0
    for mask in range(1, 1 << len(cands)):
        tot = list(base)
        count = 0
        for b in range(len(cands)):
            if mask >> b & 1:
                count += 1
                row = delta[b]
                for p in range(n):
                    tot[p] += row[p]
        score = sum(abs(x) for x in tot)
        if score < best_score - 50 or (abs(score - best_score) <= 50 and best_mask and count < best_count):
            best_score, best_mask, best_count = score, mask, count
    best = dict(spans)
    for b, (kind, i) in enumerate(cands):
        if best_mask >> b & 1:
            if kind == "demote":
                best[i] = end_of_block[i]
            else:
                best.pop(i, None)
            notes.append(f"'{rows[i]['name']}' was read as a {'group heading, not a ledger' if kind == 'demote' else 'ledger, not a group'} because that is what makes the trial balance balance.")
    return best, notes


def _repair_by_balance(rows: list[dict], spans: dict[int, int], n: int) -> tuple[dict[int, int], list[str]]:
    """Last resort for a file that was edited by hand: find a ledger that is really a group total and is being counted twice.

    A row is taken for a group total only when all three hold: removing it makes the months balance better by at least half of its own
    size; the rows right after it (up to 80) add up to within a quarter of it in most months, so it plausibly contains them; and the file
    still does not balance without the change. Nothing else is touched, and every change is reported.
    """
    notes: list[str] = []
    zero = Decimal(0)

    def total(sp: dict[int, int]) -> Decimal:
        return _imbalance(rows, [i for i in range(len(rows)) if i not in sp], n)

    now = total(spans)
    for _ in range(6):
        if now <= Decimal("0.5") * n:
            break
        best = None
        gaps = [sum((rows[i]["dr"][p] for i in range(len(rows)) if i not in spans), zero) - sum((rows[i]["cr"][p] for i in range(len(rows)) if i not in spans), zero) for p in range(n)]
        for i, rec in enumerate(rows):
            if i in spans:
                continue
            net = [rec["dr"][p] - rec["cr"][p] for p in range(n)]
            size = sum((abs(x) for x in net), zero)
            if size == 0:
                continue
            after = [abs(sum((rows[j]["dr"][p] - rows[j]["cr"][p] for j in range(i + 1, min(len(rows), i + 81)) if j not in spans), zero)) for p in range(n)]
            near = sum(1 for p in range(n) if net[p] and abs(after[p] - abs(net[p])) <= abs(net[p]) * Decimal("0.25"))
            if near < max(1, (sum(1 for x in net if x) * 6 + 9) // 10):
                continue
            new_total = sum((abs(g - x) for g, x in zip(gaps, net)), zero)
            gain = now - new_total
            if gain >= size / 2 and (best is None or gain > best[0]):
                best = (gain, i, new_total)
        if best is None:
            break
        _, i, now = best
        spans[i] = i
        notes.append(f"'{rows[i]['name']}' was read as a group total, not a ledger: removing it is what brings the months into balance, and the rows after it add up to about its amount.")
    return spans, notes


def _score(name: str, grid: list[list]) -> tuple | None:
    found = detect(grid)
    if not found:
        return None
    periods = {b["period"] for b in found["blocks"] if b["period"]}
    return (len(found["blocks"]), 1 if found.get("code_col") is not None else 0, 1 if re.search(r"mapped", name, re.I) else 0, len(periods))


def parse(content: bytes, filename: str = "", sheet: str | None = None) -> dict:
    """Months, ledgers (leaf accounts with their group path) and per-month debit/credit, from a Tally-style Excel trial balance.

    Raises ``TrialBalanceError`` when the file is not a multi-month layout (use the ordinary reader for a flat file).
    """
    sheets = read_sheets(content, filename)
    if sheet:
        sheets = [(n, g) for n, g in sheets if n == sheet]
        if not sheets:
            raise TrialBalanceError(f"There is no sheet called '{sheet}' that could be a trial balance.")
    scored = [(sc, name, grid) for name, grid in sheets if (sc := _score(name, grid))]
    all_names = [n for _, n, _ in scored]
    if not scored:
        raise TrialBalanceError("This does not look like a multi-month Tally trial balance (no months with Debit/Credit columns).")
    _, sheet_name, grid = max(scored, key=lambda t: t[0])
    found = detect(grid)
    blocks, warnings = _pick_blocks(found["blocks"])
    n = len(blocks)
    rows, skipped, below, closed = [], [], [], False
    for r, row in enumerate(grid[found["header_row"]:], found["header_row"] + 1):
        name = clean_name(row[found["name_col"]] if found["name_col"] < len(row) else "")
        if not name:
            continue
        if _TOTAL_ROW.match(name):
            skipped.append(name)
            if rows and not closed and _GRAND_TOTAL.match(name):
                try:
                    closed = _closes_the_table(*([_dec(row[b[col]] if b[col] < len(row) else None) for b in blocks] for col in ("debit_col", "credit_col")))
                except ValueError:
                    closed = False
            continue
        if closed:                                                              # an accountant's workings under the table repeat ledgers above it: never count them again
            if any(row[b[col]] not in (None, "", 0) for b in blocks for col in ("debit_col", "credit_col") if b[col] < len(row)):
                below.append(name)
            continue
        try:
            dr = [_dec(row[b["debit_col"]] if b["debit_col"] < len(row) else None) for b in blocks]
            cr = [_dec(row[b["credit_col"]] if b["credit_col"] < len(row) else None) for b in blocks]
        except ValueError as exc:
            raise TrialBalanceError(f"Row {r} ({name}): {exc}") from None
        cc = found.get("code_col")
        raw_code = row[cc] if cc is not None and cc < len(row) else None
        code = clean_name(int(raw_code) if isinstance(raw_code, float) and raw_code == int(raw_code) else raw_code)
        rows.append({"row": r, "name": name, "code": code, "dr": dr, "cr": cr})
    if not rows:
        raise TrialBalanceError("The table was found but it has no accounts.")
    spans, off = _hierarchy(rows, n)
    for i in range(len(rows) - 1):                                              # Tally lets a group and a ledger share a name: the bigger one first is the group
        if i not in spans and rows[i]["name"].lower() == rows[i + 1]["name"].lower() and any(rows[i]["dr"][q] or rows[i]["cr"][q] for q in range(n)) \
                and all(rows[i]["dr"][q] >= rows[i + 1]["dr"][q] and rows[i]["cr"][q] >= rows[i + 1]["cr"][q] for q in range(n)):
            spans[i] = i + 1
    bold = bold_rows(content, sheet_name, found["name_col"])
    found_groups = dict(spans)
    if below:
        warnings.append(f"{len(below)} row(s) below the Grand Total were left out, because the trial balance ends there: {'; '.join(below[:6])}{' ...' if len(below) > 6 else ''}.")
    spans, notes = _settle_by_balance(rows, spans, off, bold, n)
    warnings.extend(notes)
    spans, notes = _repair_by_balance(rows, spans, n)
    warnings.extend(notes)
    off = {i: v for i, v in off.items() if i in spans} if spans == found_groups else _stale_totals(rows, spans, [i for i in found_groups if i in spans], n)   # a row that changed sides changes the sums above it
    parent_stack: list[tuple[int, int]] = []                                   # (group index, end index)
    groups, order = [], []
    for i, rec in enumerate(rows):
        while parent_stack and i > parent_stack[-1][1]:
            parent_stack.pop()
        path = [rows[g]["name"] for g, _ in parent_stack]
        if i in spans:
            groups.append({"name": rec["name"], "path": path, "row": rec["row"]})
            parent_stack.append((i, spans[i]))
            continue
        rec["path"] = path
        order.append(rec)
    periods = []
    for p, b in enumerate(blocks):
        accounts = []
        for rec in order:
            dr, cr = rec["dr"][p], rec["cr"][p]
            if dr or cr:
                accounts.append({"name": rec["name"], "code": rec.get("code", ""), "group": " > ".join(rec["path"]), "path": rec["path"], "debit": q2(dr), "credit": q2(cr)})
        debit, credit = sum((a["debit"] for a in accounts), Decimal(0)), sum((a["credit"] for a in accounts), Decimal(0))
        periods.append({"period": b["period"], "accounts": accounts, "debit": q2(debit), "credit": q2(credit), "balanced": abs(debit - credit) <= Decimal("0.5")})
    stale = [f"{rows[i]['name']} in {periods[p]['period']} (by {q2(d):,.2f})" for i, bad in off.items() for p, d in bad]
    if stale:
        warnings.append(f"{len(stale)} group total(s) do not equal the ledgers under them: {'; '.join(stale[:6])}{' ...' if len(stale) > 6 else ''}. The ledger figures were used, not the group totals: has the file been edited by hand?")
    for p in periods:
        if not p["balanced"]:
            warnings.append(f"{p['period']} does not balance: debit {p['debit']:,.2f} against credit {p['credit']:,.2f}. The group structure may have been read wrongly for that month.")
    return {"sheet": sheet_name, "sheets": all_names, "periods": periods, "groups": groups, "skipped": skipped, "warnings": warnings,
            "layout": {"header_row": found["header_row"], "name_col": found["name_col"], "blocks": [{k: b[k] for k in ("period", "kind", "debit_col", "credit_col")} for b in blocks]}, "ledgers": len(order)}
