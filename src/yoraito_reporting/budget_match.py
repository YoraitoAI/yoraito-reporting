"""Which line of the report does each budget row belong to?

``budget.propose_matches`` compares names. A budget is usually kept ledger by ledger ("Courier Charges", code 40001) while the report
shows the ledger's sub-group ("40000-Communication"), so names alone match few rows. This adds, in order of trust: the **account code**
(the ledger placements remembered from the trial balance say which line a code is reported in), the **heading** the row sits under in the
budget, and the only report line of the group its name points to. Everything stays a proposal that a person can change.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .budget import _norm, propose_matches
from .tb_mapping import NAME_RULES, OWN_LINE_GROUPS

_CODE = re.compile(r"^\s*(\d{4,6})\s*-?\s*([A-Za-z])?(?![A-Za-z])")
_CURRENT_TAX = re.compile(r"^(current|income)?\s*tax(\s+expense)?$", re.IGNORECASE)


def split_code(text) -> tuple[str, str] | None:
    """``"60001-D Meeting"`` / ``"60001D"`` / ``60001`` -> (digits, letter)."""
    m = _CODE.match(str(int(text)) if isinstance(text, float) and text == int(text) else str(text or ""))
    return (m.group(1), (m.group(2) or "").upper()) if m else None


def code_lines(saved: dict[str, dict], names: list[str]) -> dict[tuple[str, str], str]:
    """``{(digits, letter): report line}`` from remembered ledger placements, for lines the report has."""
    known, out = set(names), {}
    for ledger, m in saved.items():
        code = split_code(ledger)
        if code and m.get("section") in ("income", "expense") and m.get("line") in known:
            out[code] = m["line"]
    for n in names:                                                          # a report line that is itself a ledger or group with a code
        code = split_code(n)
        if code:
            out.setdefault(code, n)
    return out


def _by_code(codes: list, table: dict[tuple[str, str], str], alone: set[str]) -> str | None:
    wanted = [c for c in (split_code(x) for x in codes or []) if c]
    exact = {table[c] for c in wanted if c in table}
    if not exact:
        exact = {line for (d, _), line in table.items() if d in {c[0] for c in wanted}}
    if not exact:                                                            # a ledger never used yet: its neighbours in the chart (4005x) say where it goes, if they agree
        exact = {line for (d, _), line in table.items() if line not in alone and d[:4] in {c[0][:4] for c in wanted}}
    return next(iter(exact)) if len(exact) == 1 else None


def propose(rows: list[dict], names: list[str], saved: dict[str, dict] | None = None, lines: list[dict] | None = None) -> list[dict]:
    """Like ``propose_matches`` (same result shape), with ``method`` also ``code``, ``heading`` or ``group``."""
    table = code_lines(saved or {}, names)
    alone = {m["line"] for m in (saved or {}).values() if m.get("group") in OWN_LINE_GROUPS and m.get("line")}      # depreciation and tax have a line of their own: no guide to their neighbours
    in_group: dict[tuple[str, str], list[str]] = {}
    for ln in lines or []:
        if ln.get("line") in names:
            in_group.setdefault((ln.get("section") or "", ln.get("group") or ""), []).append(ln["line"])
    out = propose_matches(rows, names)
    for row, p in zip(rows, out):
        if p["method"] in ("exact", "normalized"):
            continue
        name = row["line"]
        found = None
        if _CURRENT_TAX.match(name.strip()):
            found = next(((n, 0.9, "group") for n in names if re.search(r"income tax|current tax", n, re.IGNORECASE)), None)
        if not found and (line := _by_code(row.get("codes"), table, alone)):
            found = (line, 0.95, "code")
        if not found and p["confidence"] < 0.8 and row.get("heading"):
            score, line = max(((SequenceMatcher(None, _norm(row["heading"]), re.sub(r"^\d+ ", "", _norm(n))).ratio(), n) for n in names), default=(0, None))
            if score >= 0.8:
                found = (line, round(score, 2), "heading")
        if not found and p["method"] == "none":
            rule = next(((s, g) for pat, s, g in NAME_RULES if s in ("income", "expense") and pat.search(name)), None)
            only = in_group.get(rule, []) if rule else []
            if len(only) == 1:
                found = (only[0], 0.6, "group")
        if found:
            p["match"], p["confidence"], p["method"] = found
    for p in out:
        p["shared_with"] = [o["budget_line"] for o in out if o is not p and p["match"] and o["match"] == p["match"]]
    return out
