"""Map trial-balance ledgers to MIS lines, build the statements, and merge a period into a report dataset.

The mapping *proposes*; a person confirms (reedai's "propose, a human confirms" shape). Each ledger is placed by the first of:

1. **saved**      a choice a person made before for a ledger with this name (remembered across uploads);
2. **tb-type**    the file's own Type/Group column when it says Asset, Liability, Equity, Income or Expense;
3. **name rule**  keywords in the ledger name ("salaries" -> Employee cost, "rent" -> Premises ...);
4. **group hint** the file's group text ("Sales Accounts", "Current Liabilities" ...), less certain;
5. **code**       the account-code convention (1xxx assets, 2xxx liabilities, 3xxx equity, 4xxx income, 5xxx-9xxx expenses), least certain;
6. nothing: the ledger is **unmapped** and must be placed by hand.

Sections: income, expense, asset, liability, equity (or ``ignore`` to leave a ledger out). The P&L and balance sheet are then
computed in ``Decimal`` from debit/credit: income and expenses become P&L lines; assets, liabilities and equity feed the balance sheet,
where equity includes the period's profit (a trial balance only balances that way). A trial balance with an unmapped ledger therefore
fails the balance-sheet check, which is how an unmapped ledger gets noticed.
"""

from __future__ import annotations

import copy
import json
import os
import re
import threading
from decimal import Decimal
from pathlib import Path
from typing import Any

from .budget import q2
from .trial_balance import month_key, normalize_month

SECTIONS = ("income", "expense", "asset", "liability", "equity", "ignore")
_FLAG = re.IGNORECASE


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


# (pattern, section, group): evaluated in order on the ledger name; first match wins.
NAME_RULES: list[tuple[re.Pattern, str, str]] = [(re.compile(p, _FLAG), s, g) for p, s, g in [
    (r"accumulated|provision for (depreciation|doubtful)|allowance for", "asset", "Fixed assets"),
    (r"prepaid|advance (to|paid)|deposit(s)? (paid|with)|security deposit|input (gst|vat|tax)|tds receivable|receivable|debtors?", "asset", "Current assets"),
    (r"\b(interest|dividend|commission|discount|rent|other|misc\w*) (received|income|earned)\b|^(other|miscellaneous) income|\bgain (on|from)\b|interest received", "income", "Other income"),
    (r"\b(sales?|revenue|turnover|fees? (income|earned)|service (income|revenue)|subscription revenue|income from)\b", "income", "Revenue"),
    (r"cost of (goods|sales|revenue)|\bcogs\b|\bpurchases?\b|\bdirect (cost|expense)|freight (in|inward)|raw materials?|materials? (used|consumed)", "expense", "Cost of sales"),
    (r"interest (paid|expense|on loan)|finance (cost|charge)|loan interest|bank interest", "expense", "Finance cost"),
    (r"deprecia|amorti[sz]", "expense", "Depreciation"),
    (r"income tax|corporate tax|tax expense|provision for (income )?tax|current tax", "expense", "Tax"),
    (r"salar|wage|payroll|bonus|staff|employee|provident|\bpf\b|\besi\b|gratuity|contractor|freelanc|consultant fee", "expense", "Employee cost"),
    (r"market|advertis|promotion|\bads?\b|\bevents?\b|trade show|sponsor|\bseo\b|social media|brand", "expense", "Marketing"),
    (r"\brent\b|lease|electric|\bwater\b|power|utilit|maintenance|repairs?|cleaning|security (charge|service)", "expense", "Premises"),
    (r"software|subscription|saas|hosting|cloud|\bit (expense|cost)|internet|telephone|telecom|licen[cs]e|website", "expense", "Technology"),
    (r"travel|conveyance|taxi|hotel|airfare|flight|fuel|vehicle (running|expense)", "expense", "Admin"),
    (r"professional|legal|audit|accounting fee|bank charge|insurance|office (expense|supplies)|stationery|printing|postage|courier|training|donation|miscellaneous|general expense|sundry expense", "expense", "Admin"),
    (r"payable|creditors?|borrowing|\bloans?\b|overdraft|accrued|accrual|provision|output (gst|vat|tax)|\bgst\b|\bvat\b|tax payable|\btds\b|duties|deferred (revenue|income)|unearned|advance from|customer deposits?", "liability", "Current liabilities"),
    (r"share capital|\bcapital\b|reserves?|retained|surplus|drawings|owner|equity|share premium|dividend", "equity", "Equity"),
    (r"\bcash\b|\bbank\b|petty|inventory|\bstock\b|investment", "asset", "Current assets"),
    (r"fixed asset|equipment|furniture|computer|vehicle|building|\bland\b|plant|machinery|intangible|goodwill|software development|capital work", "asset", "Fixed assets"),
]]

# the file's own group / type text
TYPE_WORDS = {"asset": "asset", "assets": "asset", "liability": "liability", "liabilities": "liability", "equity": "equity", "capital": "equity",
              "income": "income", "revenue": "income", "sales": "income", "expense": "expense", "expenses": "expense", "cost of goods sold": "expense", "cogs": "expense"}
GROUP_HINTS: list[tuple[re.Pattern, str, str]] = [(re.compile(p, _FLAG), s, g) for p, s, g in [
    (r"sales|revenue|\bdirect income|income from", "income", "Revenue"), (r"indirect income|other income", "income", "Other income"),
    (r"\bdirect (expense|cost)|cost of (sales|goods)|purchase", "expense", "Cost of sales"), (r"indirect expense|expense|overhead|operating cost", "expense", "Other expenses"),
    (r"current asset|bank|cash|debtor|receivable|stock|inventory|deposits? \(asset\)|loans? \(asset\)", "asset", "Current assets"), (r"fixed asset|non.?current asset|property|plant", "asset", "Fixed assets"),
    (r"current liabilit|creditor|payable|duties|taxes|provision", "liability", "Current liabilities"), (r"loan|borrow|debt|non.?current liabilit", "liability", "Loans"),
    (r"capital|reserve|equity|surplus|retained", "equity", "Equity"),
]]


def _by_code(code: str) -> tuple[str, str] | None:
    """The common chart-of-accounts convention. Only used when the code is a plain 4-5 digit number."""
    if not re.fullmatch(r"\d{4,6}", code or ""):
        return None
    return {"1": ("asset", "Current assets"), "2": ("liability", "Current liabilities"), "3": ("equity", "Equity"), "4": ("income", "Revenue"), "5": ("expense", "Cost of sales")}.get(
        code[0], ("expense", "Other expenses") if code[0] in "6789" else None)


def propose_one(account: dict, saved: dict[str, dict] | None = None) -> dict:
    """The proposed placement of one ledger: section, group, line, how it was decided and how sure we are."""
    name, group, code = account["name"], account.get("group", ""), account.get("code", "")
    key = _norm(name)
    base = {"name": name, "code": code, "tb_group": group}
    if saved and key in saved:
        s = saved[key]
        return {**base, "section": s["section"], "group": s.get("group", ""), "line": s.get("line") or name, "method": "saved", "confidence": 1.0}
    gnorm = _norm(group)
    if gnorm in TYPE_WORDS:
        sec = TYPE_WORDS[gnorm]
        for pat, s2, g2 in NAME_RULES:                      # the type fixes the section; the name rules refine the group
            if s2 == sec and pat.search(name):
                return {**base, "section": sec, "group": g2, "line": name, "method": "tb-type", "confidence": 0.95}
        return {**base, "section": sec, "group": {"asset": "Current assets", "liability": "Current liabilities", "equity": "Equity", "income": "Revenue", "expense": "Other expenses"}[sec],
                "line": name, "method": "tb-type", "confidence": 0.9}
    for pat, sec, grp in NAME_RULES:
        if pat.search(name):
            return {**base, "section": sec, "group": grp, "line": name, "method": "name-rule", "confidence": 0.85}
    for pat, sec, grp in GROUP_HINTS:
        if group and pat.search(group):
            return {**base, "section": sec, "group": grp, "line": name, "method": "group-hint", "confidence": 0.6}
    c = _by_code(code)
    if c:
        return {**base, "section": c[0], "group": c[1], "line": name, "method": "code", "confidence": 0.5}
    return {**base, "section": None, "group": "", "line": name, "method": "none", "confidence": 0.0}


def propose(accounts: list[dict], saved: dict[str, dict] | None = None) -> list[dict]:
    return [propose_one(a, saved) for a in accounts]


def build_statements(accounts: list[dict], mapping: dict[str, dict]) -> dict:
    """P&L lines, balance-sheet totals and mapping coverage from accounts and a confirmed mapping.

    ``mapping`` is ``{ledger name: {"section", "group", "line"?}}``. A ledger with no (or an unknown) section is *unmapped*:
    it is left out and reported, because including a guess would put a wrong number in the report.
    """
    pl: dict[tuple[str, str, str], Decimal] = {}
    totals = {"asset": Decimal(0), "liability": Decimal(0), "equity": Decimal(0)}
    mapped = unmapped = ignored = 0
    unmapped_value = Decimal(0)
    unmapped_accounts = []
    for a in accounts:
        m = mapping.get(a["name"]) or mapping.get(_norm(a["name"])) or {}
        section = m.get("section")
        net = a["debit"] - a["credit"]
        if section == "ignore":
            ignored += 1
        elif section in ("income", "expense"):
            line = (m.get("line") or a["name"]).strip()
            key = (section, line, (m.get("group") or "").strip() or ("Revenue" if section == "income" else "Other expenses"))
            pl[key] = pl.get(key, Decimal(0)) + (-net if section == "income" else net)
            mapped += 1
        elif section in totals:
            totals[section] += net if section == "asset" else -net
            mapped += 1
        else:
            unmapped += 1
            unmapped_value += abs(net)
            unmapped_accounts.append(a["name"])
    income = sum((v for (s, _, _), v in pl.items() if s == "income"), Decimal(0))
    expense = sum((v for (s, _, _), v in pl.items() if s == "expense"), Decimal(0))
    profit = income - expense
    return {
        "pl": [{"line": line, "section": sec, "group": grp, "actual": q2(v)} for (sec, line, grp), v in sorted(pl.items(), key=lambda kv: (kv[0][0] != "income", kv[0][2], kv[0][1]))],
        "income": q2(income), "expenses": q2(expense), "profit": q2(profit),
        "balance_sheet": {"assets": q2(totals["asset"]), "liabilities": q2(totals["liability"]), "equity": q2(totals["equity"] + profit), "profit_included": q2(profit)},
        "mapped": mapped, "unmapped": unmapped, "ignored": ignored, "unmapped_value": q2(unmapped_value), "unmapped_accounts": unmapped_accounts,
    }


def merge_period(data: dict | None, period: str, statements: dict, tb_totals: dict, title: str = "Trial balance report") -> dict:
    """Add one period's P&L (and its trial-balance facts for the checks) to a dataset, creating the dataset when there is none."""
    p = normalize_month(period)
    if not p:
        raise ValueError(f"{period!r} is not a month: use something like Aug-26 or 2026-08.")
    d = copy.deepcopy(data) if data else {"title": title, "client_name": title, "currency": "", "symbol": "", "tolerance_pct": 5, "lines": []}
    lines = d.setdefault("lines", [])
    index = {(ln["section"], ln["line"]): ln for ln in lines}
    for row in statements["pl"]:
        ln = index.get((row["section"], row["line"]))
        if ln is None:
            ln = {"line": row["line"], "section": row["section"], "group": row["group"], "months": {}}
            lines.append(ln)
            index[(row["section"], row["line"])] = ln
        ln.pop("actual", None)
        ln.pop("budget", None)
        ln.setdefault("months", {})
        ln["months"][p] = {"actual": row["actual"], "budget": (ln["months"].get(p) or {}).get("budget", 0)}
    months = sorted({*(d.get("months") or []), p}, key=month_key)
    d["months"] = months
    d.setdefault("tb_periods", {})[p] = {
        "tb": {"debit": tb_totals["debit"], "credit": tb_totals["credit"]}, "balance_sheet": {k: statements["balance_sheet"][k] for k in ("assets", "liabilities", "equity")},
        "mapped": statements["mapped"], "unmapped": statements["unmapped"], "unmapped_value": statements["unmapped_value"]}
    for key in ("tb", "balance_sheet", "mapped", "unmapped", "unmapped_value"):       # per-period facts replace any flat ones
        d.pop(key, None)
    d["period_months"] = [max(d["tb_periods"], key=month_key)]                       # open on the latest month that has trial balance data
    return d


class MappingStore:
    """Ledger placements a person has confirmed, remembered across uploads (``tb_mapping.json`` in the data folder)."""

    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "tb_mapping.json"
        self._lock = threading.RLock()

    def get(self) -> dict[str, dict]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def remember(self, mapping: dict[str, dict]) -> int:
        clean = {_norm(n): {"section": m["section"], "group": m.get("group", ""), "line": m.get("line") or n}
                 for n, m in mapping.items() if m.get("section") in SECTIONS}
        if not clean:
            return 0
        with self._lock:
            cur = self.get()
            cur.update(clean)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(cur, indent=1, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.path)
        return len(clean)
