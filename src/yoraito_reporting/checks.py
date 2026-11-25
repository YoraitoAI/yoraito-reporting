"""Reliability checks: make sure the numbers are internally consistent before anyone signs a report.

"The engine computes, the checks make sure the result is sane." Ported in spirit from reedai's close checks. Every check
returns a row with a status (``pass`` / ``warn`` / ``fail``), a severity (``info`` / ``warning`` / ``critical``), a plain
sentence and the values behind it, so a reviewer sees what was tested and why it passed or failed. A **critical** failure
closes the sign-off gate (see ``review.py``).

A check runs only when the data it needs is supplied, so partial data gives a partial battery rather than an error:

=====================  ==============================================================  =========
check                  needs                                                           critical?
=====================  ==============================================================  =========
trial_balance          ``trial_balance`` rows, or ``tb: {debit, credit}``              yes
balance_sheet          ``balance_sheet: {assets, liabilities, equity}``                yes
profit_tieout          ``lines`` and ``reported_profit``                               yes
pat_tieout             ``reported_profit``, ``tax``, ``reported_pat``                  yes
unmapped_ratio         ``mapped``, ``unmapped`` (counts)                               >30%
negative_lines         ``lines``                                                       no
duplicate_lines        ``lines``                                                       no
budget_coverage        ``lines``                                                       no
mom_spikes             ``series`` ({line: [values]}), ``months``                       no
=====================  ==============================================================  =========

Nothing here uses an LLM and nothing needs ``yoraito_core``.
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from .budget import EXPENSE, INCOME, q2, to_decimal

DEFAULT_TOLERANCE = Decimal("0.50")
UNMAPPED_WARN, UNMAPPED_FAIL = Decimal("0.15"), Decimal("0.30")
NO_BUDGET_WARN, NO_BUDGET_FAIL = Decimal("0.20"), Decimal("0.50")


def _row(check_id: str, name: str, status: str, severity: str, detail: str, values: dict | None = None) -> dict:
    return {"id": check_id, "check": name, "status": status, "severity": severity, "detail": detail, "values": values or {}}


def _fmt(v: Decimal) -> str:
    return f"{v:,.2f}"


def trial_balance_balances(debit: Any, credit: Any, tolerance: Any = DEFAULT_TOLERANCE) -> dict:
    dr, cr, tol = to_decimal(debit, "debit"), to_decimal(credit, "credit"), to_decimal(tolerance, "tolerance")
    gap = abs(dr - cr)
    ok = gap <= tol
    return _row("trial_balance", "Trial balance balances", "pass" if ok else "fail", "info" if ok else "critical",
                f"Total debit {_fmt(dr)} against total credit {_fmt(cr)}"
                + ("." if ok else f": out by {_fmt(gap)}. A trial balance must balance; check for missing or group/rollup rows."),
                {"debit": q2(dr), "credit": q2(cr), "gap": q2(gap)})


def balance_sheet_equation(assets: Any, liabilities: Any, equity: Any, tolerance: Any = DEFAULT_TOLERANCE) -> dict:
    a, l, e, tol = (to_decimal(assets, "assets"), to_decimal(liabilities, "liabilities"), to_decimal(equity, "equity"),
                    to_decimal(tolerance, "tolerance"))
    gap = abs(a - (l + e))
    ok = gap <= tol
    return _row("balance_sheet", "Assets equal liabilities plus equity", "pass" if ok else "fail", "info" if ok else "critical",
                f"Assets {_fmt(a)} against liabilities {_fmt(l)} + equity {_fmt(e)} = {_fmt(l + e)}"
                + ("." if ok else f": out by {_fmt(gap)}."),
                {"assets": q2(a), "liabilities": q2(l), "equity": q2(e), "gap": q2(gap)})


def profit_tieout(income: Decimal, expenses: Decimal, reported_profit: Any, tolerance: Any = DEFAULT_TOLERANCE) -> dict:
    reported, tol = to_decimal(reported_profit, "reported profit"), to_decimal(tolerance, "tolerance")
    expected = income - expenses
    ok = abs(expected - reported) <= tol
    return _row("profit_tieout", "Income less expenses equals reported profit", "pass" if ok else "fail", "info" if ok else "critical",
                f"Income {_fmt(income)} - expenses {_fmt(expenses)} = {_fmt(expected)}; the report shows {_fmt(reported)}.",
                {"income": q2(income), "expenses": q2(expenses), "expected": q2(expected), "reported": q2(reported)})


def pat_tieout(reported_profit: Any, tax: Any, reported_pat: Any, tolerance: Any = DEFAULT_TOLERANCE) -> dict:
    p, t, pat, tol = (to_decimal(reported_profit), to_decimal(tax, "tax"), to_decimal(reported_pat, "profit after tax"),
                      to_decimal(tolerance, "tolerance"))
    expected = p - t
    ok = abs(expected - pat) <= tol
    return _row("pat_tieout", "Profit less tax equals profit after tax", "pass" if ok else "fail", "info" if ok else "critical",
                f"Profit {_fmt(p)} - tax {_fmt(t)} = {_fmt(expected)}; the report shows {_fmt(pat)}.",
                {"profit": q2(p), "tax": q2(t), "expected": q2(expected), "reported": q2(pat)})


def unmapped_ratio(mapped: int, unmapped: int, unmapped_value: Any = 0) -> dict:
    total = mapped + unmapped
    ratio = Decimal(unmapped) / total if total else Decimal(0)
    status, severity = (("pass", "info") if ratio < UNMAPPED_WARN else ("warn", "warning") if ratio < UNMAPPED_FAIL
                        else ("fail", "critical"))
    return _row("unmapped_ratio", f"Accounts mapped to report lines ({unmapped} of {total} unmapped)", status, severity,
                f"{ratio:.0%} of accounts are not mapped to a report line (value {_fmt(to_decimal(unmapped_value))}). "
                f"Unmapped accounts are missing from the report. Below {UNMAPPED_WARN:.0%} is healthy; above {UNMAPPED_FAIL:.0%} blocks sign-off.",
                {"unmapped": unmapped, "total": total, "ratio": q2(ratio * 100), "unmapped_value": q2(to_decimal(unmapped_value))})


def negative_lines(lines: list[dict]) -> dict:
    bad = [ln.get("line", "") for ln in lines if to_decimal(ln.get("actual")) < 0]
    if bad:
        return _row("negative_lines", "No negative lines", "warn", "warning",
                    f"{len(bad)} line(s) have a negative actual (a reversal, a credit note or a wrong sign): {', '.join(bad[:5])}.",
                    {"lines": bad})
    return _row("negative_lines", "No negative lines", "pass", "info", "Every line has a zero or positive actual.")


def duplicate_lines(lines: list[dict]) -> dict:
    counts = Counter((ln.get("section"), str(ln.get("line", "")).strip().lower()) for ln in lines)
    dupes = sorted({name for (_, name), n in counts.items() if n > 1 and name})
    if dupes:
        return _row("duplicate_lines", "Line names are unique", "warn", "warning",
                    f"{len(dupes)} line name(s) appear more than once and may be double counted: {', '.join(dupes[:5])}.", {"lines": dupes})
    return _row("duplicate_lines", "Line names are unique", "pass", "info", "No line name is repeated.")


def budget_coverage(lines: list[dict]) -> dict:
    active = [ln for ln in lines if to_decimal(ln.get("actual")) != 0]
    missing = [ln.get("line", "") for ln in active if to_decimal(ln.get("budget")) == 0]
    if not active:
        return _row("budget_coverage", "Lines have a budget", "pass", "info", "No line has an actual to compare.")
    ratio = Decimal(len(missing)) / len(active)
    status, severity = ("pass", "info") if ratio < NO_BUDGET_WARN else ("warn", "warning")
    detail = f"{len(missing)} of {len(active)} active line(s) have no budget ({ratio:.0%})."
    if status != "pass":
        detail += f" Variance cannot be judged for them: {', '.join(missing[:5])}."
    return _row("budget_coverage", "Lines have a budget", status, severity, detail,
                {"missing": missing, "ratio": q2(ratio * 100)})


def mom_spikes(series: dict[str, list], months: list[str], factor: Any = 2, floor: Any = 0) -> dict:
    """Lines whose month-on-month move exceeds ``factor`` times the prior month and is at least ``floor`` in size.

    The floor keeps a 1 -> 3 move on a tiny line from drowning out the moves that matter.
    """
    f, flr = to_decimal(factor, "factor"), to_decimal(floor, "floor")
    spikes = []
    for line, values in series.items():
        vals = [to_decimal(v) for v in values]
        for i in range(1, min(len(vals), len(months))):
            prev, cur = vals[i - 1], vals[i]
            if prev == 0:
                continue
            if abs(cur) / abs(prev) > f and abs(cur - prev) >= flr:
                spikes.append({"line": line, "from": months[i - 1], "to": months[i], "previous": q2(prev), "current": q2(cur),
                               "ratio": q2(abs(cur) / abs(prev))})
    if spikes:
        return _row("mom_spikes", f"No month-on-month spikes (over {f}x)", "warn", "warning",
                    f"{len(spikes)} move(s) are more than {f}x the prior month: "
                    + ", ".join(f"{s['line']} {s['from']}->{s['to']}" for s in spikes[:4]) + ". Often a reclassification or an error.",
                    {"spikes": spikes})
    return _row("mom_spikes", f"No month-on-month spikes (over {f}x)", "pass", "info", "No line jumped abnormally between months.")


def run_battery(data: dict, tolerance: Any = DEFAULT_TOLERANCE) -> dict:
    """Run every check whose inputs are present in ``data`` (see the module table)."""
    checks: list[dict] = []
    lines = data.get("lines") or []
    tb = data.get("tb")
    if data.get("trial_balance"):
        dr = sum((to_decimal(r.get("debit")) for r in data["trial_balance"]), Decimal(0))
        cr = sum((to_decimal(r.get("credit")) for r in data["trial_balance"]), Decimal(0))
        checks.append(trial_balance_balances(dr, cr, tolerance))
    elif tb:
        checks.append(trial_balance_balances(tb.get("debit"), tb.get("credit"), tolerance))
    bs = data.get("balance_sheet")
    if bs:
        checks.append(balance_sheet_equation(bs.get("assets"), bs.get("liabilities"), bs.get("equity"), tolerance))
    if lines and data.get("reported_profit") not in (None, ""):
        income = sum((to_decimal(ln.get("actual")) for ln in lines if ln.get("section") == INCOME), Decimal(0))
        expenses = sum((to_decimal(ln.get("actual")) for ln in lines if ln.get("section") == EXPENSE), Decimal(0))
        checks.append(profit_tieout(income, expenses, data["reported_profit"], tolerance))
    if data.get("reported_profit") not in (None, "") and data.get("tax") not in (None, "") and data.get("reported_pat") not in (None, ""):
        checks.append(pat_tieout(data["reported_profit"], data["tax"], data["reported_pat"], tolerance))
    if data.get("mapped") is not None or data.get("unmapped") is not None:
        checks.append(unmapped_ratio(int(data.get("mapped") or 0), int(data.get("unmapped") or 0), data.get("unmapped_value", 0)))
    if lines:
        checks += [negative_lines(lines), duplicate_lines(lines), budget_coverage(lines)]
    if data.get("series") and data.get("months"):
        checks.append(mom_spikes(data["series"], data["months"], data.get("spike_factor", 2), data.get("spike_floor", 0)))
    blockers = [c for c in checks if c["status"] == "fail" and c["severity"] == "critical"]
    return {
        "has_data": bool(checks), "total": len(checks),
        "pass": sum(c["status"] == "pass" for c in checks), "warn": sum(c["status"] == "warn" for c in checks),
        "fail": sum(c["status"] == "fail" for c in checks), "critical": len(blockers),
        "gate_open": bool(checks) and not blockers,
        "blockers": [f"{c['check']}: {c['detail']}" for c in blockers] or ([] if checks else ["No data to check: supply report lines or a trial balance."]),
        "checks": checks,
    }
