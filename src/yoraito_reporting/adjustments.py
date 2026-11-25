"""Adjusting entries on a trial balance: how an accountant gets from the system's figures to the figures that are reported.

A trial balance straight from an accounting system is rarely the last word. An accountant fixes a total that was edited by hand,
moves a balance to retained earnings, books an accrual that has not reached the ledger. Done silently in a spreadsheet those fixes are
what nobody can later explain. Here each one is an entry with a **month, a ledger, a side, an amount and a reason**: it is applied to the
trial balance before the statements are built, it is stored with the report (who, when, why) so it appears in the audit trail and in the
exported workbook, and it changes the report's fingerprint so a signed-off report that gains an adjustment needs reviewing again.

An adjustment is one leg. A balanced pair of legs keeps the trial balance balanced; a single leg is allowed because the common case is
a balancing figure to retained earnings, and the report then says the adjusted trial balance still balances (or does not).

Pure ``Decimal``; nothing here needs ``yoraito_core``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from .budget import q2, to_decimal
from .trial_balance import normalize_month

MAX_ADJUSTMENTS = 500


def normalise(raw: Any, user: str = "") -> list[dict]:
    """Validate a list of ``{period, name, debit|credit, memo}`` and return clean entries. Raises ``ValueError`` with a plain message."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValueError("adjustments must be a list")
    if len(raw) > MAX_ADJUSTMENTS:
        raise ValueError(f"at most {MAX_ADJUSTMENTS} adjustments")
    out = []
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for n, a in enumerate(raw, 1):
        if not isinstance(a, dict):
            raise ValueError(f"adjustment {n} must be an object")
        period = normalize_month(a.get("period"))
        if not period:
            raise ValueError(f"adjustment {n}: {a.get('period')!r} is not a month (use something like Aug-26)")
        name = " ".join(str(a.get("name") or "").split())
        if not name or len(name) > 150:
            raise ValueError(f"adjustment {n}: name the ledger (up to 150 characters)")
        memo = " ".join(str(a.get("memo") or "").split())
        if not memo:
            raise ValueError(f"adjustment {n} ({name}): give the reason: an adjustment nobody can explain is what makes a report untrustworthy")
        if len(memo) > 300:
            raise ValueError(f"adjustment {n}: the reason is limited to 300 characters")
        dr, cr = to_decimal(a.get("debit") or 0, "debit"), to_decimal(a.get("credit") or 0, "credit")
        if dr < 0 or cr < 0 or (dr and cr) or not (dr or cr):
            raise ValueError(f"adjustment {n} ({name}): give either a debit or a credit amount, above zero, not both")
        out.append({"period": period, "name": name, "debit": str(q2(dr)), "credit": str(q2(cr)), "memo": memo, "by": str(a.get("by") or user)[:60], "at": str(a.get("at") or now)})
    return out


def apply(accounts: list[dict], adjustments: list[dict], period: str) -> list[dict]:
    """The accounts with this period's adjustments added to the named ledgers (a new ledger is added when the name is not there)."""
    out = [dict(a) for a in accounts]
    index = {a["name"].lower(): a for a in out}
    for adj in adjustments:
        if adj["period"] != period:
            continue
        dr, cr = to_decimal(adj["debit"]), to_decimal(adj["credit"])
        target = index.get(adj["name"].lower())
        if target is None:
            target = {"name": adj["name"], "code": "", "group": "Adjustment", "debit": Decimal(0), "credit": Decimal(0)}
            out.append(target)
            index[adj["name"].lower()] = target
        target["debit"] = to_decimal(target["debit"]) + dr
        target["credit"] = to_decimal(target["credit"]) + cr
    return out


def totals(accounts: list[dict]) -> dict[str, Decimal]:
    debit = sum((to_decimal(a["debit"]) for a in accounts), Decimal(0))
    credit = sum((to_decimal(a["credit"]) for a in accounts), Decimal(0))
    return {"debit": debit, "credit": credit, "difference": debit - credit}


def merge_into(existing: list[dict] | None, new: list[dict], periods: set[str]) -> list[dict]:
    """Keep the adjustments for months not in this upload; replace the ones for months that are (a re-upload restates them)."""
    kept = [a for a in (existing or []) if a.get("period") not in periods]
    return sorted(kept + new, key=lambda a: (a["period"], a["at"]))
