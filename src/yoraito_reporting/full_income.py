"""Income that was booked after costs were taken out of it, shown in full again.

Some firms are paid by a group company that first deducts the costs it carried for them, so the trial balance only holds the net amount.
The accountant's own report then shows the full income and the deducted costs as expenses; profit is the same either way. The amounts are
in that report sheet, not in the trial balance, so this module reads them there and proposes them as **adjusting entries**: income is
credited and each cost is debited by the same total, in each month. Nothing is guessed: the proposal is made only when, in *every* month of
the trial balance, the sheet's income less its lines marked as having no account code ("NA") equals an income ledger of the trial balance.
"""

from __future__ import annotations

import io
import re
from decimal import Decimal
from typing import Any

from .budget import _find_header_row, _name_column, kind_columns, q2, to_decimal

GROUP = "Costs deducted from income"
TOLERANCE = Decimal("1")
_NO_CODE = re.compile(r"^\s*n\s*[./]?\s*a\.?\s*$", re.IGNORECASE)


def _amount(row: tuple, col: int) -> Decimal | None:
    value = row[col] if col < len(row) else None
    if value is None or (isinstance(value, str) and not value.strip()):
        return Decimal(0)
    try:
        return to_decimal(value)
    except ValueError:
        return None


def _uncoded_rows(rows: list[tuple], months: list[str]) -> list[tuple[str, dict[str, Decimal]]]:
    """The lines whose code cell says "NA", with their actual figure for each month."""
    head = _find_header_row(rows)
    cols = {m: c for c, m in kind_columns(rows, head, "actual").items()}
    if not all(m in cols for m in months):
        return []
    name_col = _name_column(rows, head, min(cols.values()))
    out = []
    for row in rows[head + 2:]:
        name = " ".join(str(row[name_col] or "").split()) if name_col < len(row) else ""
        if not name or not any(_NO_CODE.match(str(row[c] or "")) for c in range(min(name_col, len(row)))):
            continue
        amounts = {m: _amount(row, cols[m]) for m in months}
        if all(v is not None for v in amounts.values()):
            out.append((name, amounts))
    return out


def propose(content: bytes, periods: list[dict], skip_sheets: list[str] | None = None) -> dict[str, Any] | None:
    """``{"sheet", "ledger", "entries", "mapping", "totals"}`` for a workbook whose report sheet proves the deduction, else ``None``.

    ``periods`` are the months of the trial balance as ``tally_tb.parse`` returns them.
    """
    import openpyxl

    months = [p["period"] for p in periods]
    ledgers = {p["period"]: {} for p in periods}
    for p in periods:
        for a in p["accounts"]:
            ledgers[p["period"]][a["name"]] = ledgers[p["period"]].get(a["name"], Decimal(0)) + a["credit"] - a["debit"]
    income = [n for n in ledgers[months[0]] if all(ledgers[m].get(n, 0) > 0 for m in months)]
    taken = {n.lower() for m in months for n in ledgers[m]}
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception:
        return None
    try:
        for sheet in wb.sheetnames:
            if sheet in (skip_sheets or []):
                continue
            lines = _uncoded_rows(list(wb[sheet].iter_rows(min_row=1, max_row=2000, max_col=100, values_only=True)), months)
            if len(lines) < 2:
                continue
            (_, full), costs = lines[0], [(n, a) for n, a in lines[1:] if any(a.values())]
            if not costs or any(n.lower() in taken for n, _ in costs) or len({n.lower() for n, _ in costs}) != len(costs):
                continue
            deducted = {m: sum((a[m] for _, a in costs), Decimal(0)) for m in months}
            if not all(deducted[m] >= 0 for m in months) or not any(deducted.values()):
                continue
            ledger = next((n for n in income if all(abs(full[m] - deducted[m] - ledgers[m][n]) <= TOLERANCE for m in months)), None)
            if ledger:
                return _entries(sheet, ledger, costs, months, ledgers)
    finally:
        wb.close()
    return None


def _entries(sheet: str, ledger: str, costs: list, months: list[str], ledgers: dict) -> dict[str, Any]:
    entries, totals = [], []
    for m in months:
        total = Decimal(0)
        for name, amounts in costs:
            v = q2(amounts[m])
            if v:
                total += v
                entries.append({"period": m, "name": name, "debit" if v > 0 else "credit": str(abs(v)), "memo": f"Cost deducted from income before it was booked (sheet {sheet})"[:300]})
        if total:
            entries.append({"period": m, "name": ledger, "credit": str(total), "memo": f"Income shown before the costs deducted from it (sheet {sheet})"[:300]})
        totals.append({"period": m, "net": q2(ledgers[m][ledger]), "deducted": total, "full": q2(ledgers[m][ledger] + total)})
    return {"sheet": sheet, "ledger": ledger, "entries": entries, "totals": totals,
            "mapping": {name: {"section": "expense", "group": GROUP, "line": name} for name, _ in costs}}
