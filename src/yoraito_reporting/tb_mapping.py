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
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any

from .atomic import replace
from .budget import q2
from .cashflow import is_cash
from .trial_balance import _MONTHS, month_key, normalize_month

SECTIONS = ("income", "expense", "asset", "liability", "equity", "ignore")
_FLAG = re.IGNORECASE


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


# (pattern, section, group): evaluated in order on the ledger name; first match wins.
NAME_RULES: list[tuple[re.Pattern, str, str]] = [(re.compile(p, _FLAG), s, g) for p, s, g in [
    (r"interest (on|from) (fixed )?(deposits?|investments?)|interest (from|on) (bank|fd)|dividends? (on|from) investments?|unreali[sz]ed gain|gain ?/ ?loss on|trusteeship|profit on sale", "income", "Other income"),
    (r"brokerage|interest on tds|round(ing)? ?off|exchange (gain|loss)|unreali[sz]ed loss", "expense", "Admin"),
    (r"profit (and|&) loss|\bp ?& ?l\b (a/?c|account)|appropriation account", "equity", "Equity"),
    (r"accumulated|provision for (depreciation|doubtful|bad)|allowance for", "asset", "Fixed assets"),
    (r"payable|payables|accrued|accruals?|deferred (revenue|income)|unearned|advances? (from|received)|customer deposits?|provision for|output (gst|vat|tax)|sales tax|tax payable|\bwithholding\b", "liability", "Current liabilities"),
    (r"prepaid|advance (to|paid)|deposit(s)? (paid|with)|security deposit|input (gst|vat|tax)|tds receivable|receivable|debtors?", "asset", "Current assets"),
    (r"\b(interest|dividend|commission|discount|rent|other|misc\w*) (received|income|earned)\b|^(other|miscellaneous) income|\bgain (on|from)\b|interest received", "income", "Other income"),
    (r"\b(sales?|revenue|turnover|fees? (income|earned)|service (income|revenue)|subscription revenue|income from)\b", "income", "Revenue"),
    (r"cost of (goods|sales|revenue)|\bcogs\b|\bpurchases?\b|\bdirect (cost|expense)|freight (in|inward)|raw materials?|materials? (used|consumed)", "expense", "Cost of sales"),
    (r"interest (paid|expense|on loan)|finance (cost|charge)|loan interest|bank interest", "expense", "Finance cost"),
    (r"deprecia|amorti[sz]", "expense", "Depreciation"),
    (r"income tax|corporate tax|tax expense|current tax|deferred tax(?! liabilit| asset)", "expense", "Tax"),
    (r"salar|wage|payroll|bonus|staff|employee|provident|\bpf\b|\besi\b|gratuity|contractor|freelanc|consultant fee", "expense", "Employee cost"),
    (r"market|advertis|promotion|\bads?\b|\bevents?\b|trade show|sponsor|\bseo\b|social media|brand", "expense", "Marketing"),
    (r"\brent\b|lease|electric|\bwater\b|power|utilit|maintenance|\bmtce\b|\bmaint\b|repairs?|cleaning|security (charge|service)", "expense", "Premises"),
    (r"software|subscription|saas|hosting|cloud|\bit (expense|cost)|internet|telephone|telecom|licen[cs]e|website", "expense", "Technology"),
    (r"travel|conveyance|taxi|hotel|airfare|flight|fuel|vehicle (running|expense)|mileage|lodging|\bmeals?\b|subsistence|per diem", "expense", "Admin"),
    (r"professional|legal|audit|accounting fee|bank (service )?charges?|bank fees?|insurance|office (expense|supplies)|stationery|printing|postage|courier|training|donation|miscellaneous|general expense|sundry expense", "expense", "Admin"),
    (r"\bsvcs?\b|\bservices\b|\bsupplies\b|service charges?", "expense", "Admin"),          # "Computer Systems Design Svc" is a bill, not a computer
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


DEFAULT_GROUP = {"income": "Revenue", "expense": "Other expenses", "asset": "Current assets", "liability": "Current liabilities", "equity": "Equity"}
# every group this module proposes, and the section it belongs to: "Technology" is an expense group, never a revenue one
SECTION_OF_GROUP: dict[str, str] = {**{g: s for _, s, g in NAME_RULES + GROUP_HINTS}, **{g: s for s, g in DEFAULT_GROUP.items()}, "Investments": "asset", "Loans": "liability"}


def group_for(section: str | None, group: str | None) -> str:
    """The group a ledger is reported under. A group of ours that belongs to another section (left behind when a person moved the
    ledger from expenses to income) gives way to the section's default; a group a person typed themselves is kept."""
    g = (group or "").strip()
    if not g or SECTION_OF_GROUP.get(g, section) != section:
        return DEFAULT_GROUP.get(section or "", "")
    return g


def _by_code(code: str) -> tuple[str, str] | None:
    """The common chart-of-accounts convention. Only used when the code is a plain 4-5 digit number."""
    if not re.fullmatch(r"\d{4,6}", code or ""):
        return None
    return {"1": ("asset", "Current assets"), "2": ("liability", "Current liabilities"), "3": ("equity", "Equity"), "4": ("income", "Revenue"), "5": ("expense", "Cost of sales")}.get(
        code[0], ("expense", "Other expenses") if code[0] in "6789" else None)


# The top-level group of a ledger (Tally's primary groups and their common spellings) says which statement it belongs to.
PRIMARY_GROUPS: list[tuple[re.Pattern, str]] = [(re.compile(p, _FLAG), s) for p, s in [
    (r"capital account|reserves? (and|&)|partners?['’]? (capital|fund)|proprietor|share ?holders?", "equity"),
    (r"current liabilit|loans? \(liabilit|secured loans?|unsecured loans?|borrowings|non.?current liabilit|duties (and|&) taxes", "liability"),
    (r"fixed assets?|investments?|current assets?|non.?current assets?|deposits? \(asset|loans? (and|&) advances \(asset|misc\w* expenses \(asset", "asset"),
    (r"sales accounts?|direct incomes?|indirect incomes?|^income\b|revenue", "income"),
    (r"purchase accounts?|direct expenses?|indirect expenses?|^expenses?\b|cost of", "expense"),
]]


# profit before tax and the cash flow need these on their own, wherever the books file them (an adviser's fee about tax is not tax)
OWN_LINE_GROUPS = ("Tax", "Depreciation")
_NOT_OWN_LINE = re.compile(r"\bfees?\b|profession|consult|advis|interest|penalt", _FLAG)


def _by_path(path: list[str], name: str) -> dict | None:
    """Section, group and line from a Tally-style group path, or None when the top group is not one we know."""
    if not path:
        return None
    top = next((sec for pat, sec in PRIMARY_GROUPS if pat.search(path[0])), None)
    if not top:
        return None
    default = {"asset": "Current assets", "liability": "Current liabilities", "equity": "Equity", "income": "Revenue", "expense": "Other expenses"}[top]
    if top == "asset" and re.search(r"fixed asset|non.?current asset", path[0], _FLAG):
        default = "Fixed assets"
    elif top == "asset" and re.search(r"investment", path[0], _FLAG):
        default = "Investments"
    elif top == "liability" and re.search(r"loan|borrowing", path[0], _FLAG):
        default = "Loans"
    group = next((g for pat, sec, g in NAME_RULES if sec == top and pat.search(name)), None) or (path[1] if len(path) > 1 else default)
    line = path[1] if top in ("income", "expense") and len(path) > 1 else name          # the P&L is reported at sub-group level, as accountants do
    if top == "expense" and group in OWN_LINE_GROUPS and not _NOT_OWN_LINE.search(name):
        line = name
    return {"section": top, "group": group, "line": line}


def _propose_core(account: dict, saved: dict[str, dict] | None = None) -> dict:
    """The proposed placement of one ledger: section, group, line, how it was decided and how sure we are."""
    name, group, code = account["name"], account.get("group", ""), account.get("code", "")
    key = _norm(name)
    base = {"name": name, "code": code, "tb_group": group}
    if saved and key in saved:
        s = saved[key]
        path = account.get("path") or []
        if s["section"] == "expense" and s.get("group") in OWN_LINE_GROUPS and len(path) > 1 and s.get("line") == path[1]:
            placed = _by_path(path, name)                       # remembered from when tax and depreciation were still folded into their sub-group's line
            if placed and placed["section"] == "expense":
                s = {**s, "line": placed["line"]}
        return {**base, "section": s["section"], "group": s.get("group", ""), "line": s.get("line") or name, "method": "saved", "confidence": 1.0, **({"net": True} if s.get("net") else {})}
    if re.search(r"profit (and|&) loss|\bp ?& ?l\b (a/?c|account)|appropriation account|retained earnings", name, _FLAG):
        return {**base, "section": "equity", "group": "Equity", "line": name, "method": "name-rule", "confidence": 0.85}          # wherever the file lists it, this is never an expense
    code_text = str(code or "").strip()
    if code_text and not re.fullmatch(r"[\d\s.]+[A-Za-z]?", code_text) and code_text.upper() not in ("IT", "DT"):
        # a text code is the accountant's own MIS line for this ledger ("GST Input tax credit", "Statutory dues payable")
        base_p = _by_path(account.get("path") or [], name)
        sec_p = base_p["section"] if base_p else next((s2 for pat, s2, g2 in NAME_RULES if pat.search(name)), None)
        if sec_p:
            return {**base, "section": sec_p, "group": (base_p or {}).get("group") or next((g2 for pat, s2, g2 in NAME_RULES if s2 == sec_p and pat.search(name)), ""), "line": code_text, "method": "accountant-code", "confidence": 0.95}
    placed = _by_path(account.get("path") or [], name)
    if placed:
        return {**base, **placed, "method": "tally-group", "confidence": 0.9}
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


def propose_one(account: dict, saved: dict[str, dict] | None = None) -> dict:
    """``_propose_core`` plus a **sign guard**: a keyword match whose balance is on the unusual side (a "sales" ledger with a debit
    balance, an expense with a credit balance, an overdrawn bank) is not trusted. It keeps its proposal but drops below the
    confidence bar and is marked ``flag: "sign"``, so it is listed for a person to check. Reedai learned this the hard way
    ("Professional fees" landed in revenue and corrupted profit). A choice a person already made is never second-guessed.

    A guess from the name or the file's group text is also checked against a numeric account code. When the balance is unusual for the
    name's section but usual for the code's ("Licenses ... Fees" with a credit balance and a 4xxx code is income, not a software cost),
    the code's section is proposed instead, still flagged ``sign``. When the code puts the ledger on the other statement (P&L against
    balance sheet: "Computer ..." named like an asset under a 5xxx expense code), it is marked ``flag: "code"`` and left for a person."""
    r = _propose_core(account, saved)
    d, c = account.get("debit"), account.get("credit")
    if r["method"] == "saved" or d is None or c is None or not r["section"] or r["section"] == "ignore" or CONTRA.search(account["name"]):
        return r                                          # a contra account (accumulated depreciation) is meant to sit on the other side
    net = Decimal(str(d)) - Decimal(str(c))
    by_code = _by_code(str(r.get("code") or "").strip()) if r["method"] in ("name-rule", "group-hint") else None
    if _unusual(r["section"], net):
        if by_code and by_code[0] != r["section"] and not _unusual(by_code[0], net):
            return {**r, "section": by_code[0], "group": by_code[1], "method": "code", "confidence": 0.5, "flag": "sign"}
        return {**r, "confidence": min(r["confidence"], 0.5), "flag": "sign"}
    if by_code and (by_code[0] in ("income", "expense")) != (r["section"] in ("income", "expense")):
        return {**r, "confidence": min(r["confidence"], 0.5), "flag": "code"}
    return r


def _unusual(section: str, net: Decimal) -> bool:
    return (section in ("income", "liability", "equity") and net > 0) or (section in ("expense", "asset") and net < 0)


def propose(accounts: list[dict], saved: dict[str, dict] | None = None) -> list[dict]:
    return [propose_one(a, saved) for a in accounts]


# contra accounts reduce the asset they belong to, so a credit balance there is never split off to the liability side
CONTRA = re.compile(r"accumulated|allowance for|provision for (depreciation|doubtful|bad|impairment)|impairment|less:", re.IGNORECASE)


def build_statements(accounts: list[dict], mapping: dict[str, dict], gross: bool = False) -> dict:
    """P&L lines, balance-sheet lines and totals, and mapping coverage from accounts and a confirmed mapping.

    ``mapping`` is ``{ledger name: {"section", "group", "line"?}}``. A ledger with no (or an unknown) section is *unmapped*:
    it is left out and reported, because including a guess would put a wrong number in the report. Ledgers that share a
    line name are added together (the first group wins).

    ``gross=True`` presents balance-sheet ledgers the way statutory accounts do: a debit balance inside a liability (GST input credit,
    a supplier you have paid in advance) is shown as an **asset**, and a credit balance inside an asset (an overdrawn bank) as a **liability**,
    instead of being netted off. A group ledger that carries both debits and credits (Sundry Creditors with some suppliers owed and some
    paid in advance) is split by side. Equity stays net. Total assets and total liabilities both grow by the same amount, so the sheet still balances.
    """
    pl: dict[tuple[str, str], list] = {}
    bs: dict[tuple[str, str], list] = {}
    totals = {"asset": Decimal(0), "liability": Decimal(0), "equity": Decimal(0)}
    mapped = unmapped = ignored = 0
    unmapped_value = Decimal(0)
    unmapped_accounts = []
    defaults = {"income": "Revenue", "expense": "Other expenses", "asset": "Current assets", "liability": "Current liabilities", "equity": "Equity"}
    for a in accounts:
        m = mapping.get(a["name"]) or mapping.get(_norm(a["name"])) or {}
        section = m.get("section")
        net = a["debit"] - a["credit"]
        line = (m.get("line") or a["name"]).strip()
        group = group_for(section, m.get("group")) if section in defaults else (m.get("group") or "").strip()
        if section == "ignore":
            ignored += 1
        elif section in ("income", "expense"):
            entry = pl.setdefault((section, line), [Decimal(0), group])
            entry[0] += -net if section == "income" else net
            mapped += 1
        elif gross and not m.get("net") and not CONTRA.search(line) and section in ("asset", "liability"):          # "net": an offset a person asked for (tax provision against advance tax), shown as one signed figure
            own, other = (a["debit"], a["credit"]) if section == "asset" else (a["credit"], a["debit"])
            other_sec = "liability" if section == "asset" else "asset"
            totals[section] += own
            if own or not other:                                                    # a ledger that sits wholly on the other side leaves no empty line behind
                entry = bs.setdefault((section, line), [Decimal(0), group])
                entry[0] += own
            if other:
                totals[other_sec] += other
                moved = bs.setdefault((other_sec, f"{line} ({'credit' if section == 'asset' else 'debit'} balance)"), [Decimal(0), "Other credit balances" if other_sec == "liability" else "Advances and other debit balances"])
                moved[0] += other
            mapped += 1
        elif section in totals:
            amount = net if section == "asset" else -net
            totals[section] += amount
            entry = bs.setdefault((section, line), [Decimal(0), group])
            entry[0] += amount
            mapped += 1
        else:
            unmapped += 1
            unmapped_value += abs(net)
            unmapped_accounts.append(a["name"])
    income = sum((v[0] for (sec, _), v in pl.items() if sec == "income"), Decimal(0))
    expense = sum((v[0] for (sec, _), v in pl.items() if sec == "expense"), Decimal(0))
    profit = income - expense
    return {
        "pl": [{"line": ln, "section": sec, "group": v[1], "actual": q2(v[0])} for (sec, ln), v in sorted(pl.items(), key=lambda kv: (kv[0][0] != "income", kv[1][1], kv[0][1]))],
        "bs_lines": [{"line": ln, "section": sec, "group": v[1], "amount": q2(v[0]), "cash": sec == "asset" and is_cash({"line": ln, "section": sec})}
                     for (sec, ln), v in sorted(bs.items(), key=lambda kv: (["asset", "liability", "equity"].index(kv[0][0]), kv[1][1], kv[0][1]))],
        "income": q2(income), "expenses": q2(expense), "profit": q2(profit),
        "balance_sheet": {"assets": q2(totals["asset"]), "liabilities": q2(totals["liability"]), "equity": q2(totals["equity"] + profit), "profit_included": q2(profit)},
        "mapped": mapped, "unmapped": unmapped, "ignored": ignored, "unmapped_value": q2(unmapped_value), "unmapped_accounts": unmapped_accounts,
    }


def _fy_year(label: str, fy_start: int) -> int:
    n = normalize_month(label)
    month = _MONTHS.index(n[:3].lower()) + 1
    return 2000 + int(n[-2:]) - (0 if month >= fy_start else 1)


def to_monthly(pl_rows: list[dict], data: dict | None, period: str, fy_start: int = 1) -> list[dict]:
    """Turn **year-to-date** income and expense figures into this month's movement: this file's figure less what the report already
    holds for the earlier months of the same financial year. The first month of a year needs no change."""
    p = normalize_month(period)
    prior: dict[tuple[str, str], Decimal] = {}
    for ln in (data or {}).get("lines", []):
        total = Decimal(0)
        for m, cell in (ln.get("months") or {}).items():
            if m != p and normalize_month(m) and _fy_year(m, fy_start) == _fy_year(p, fy_start) and month_key(m) < month_key(p):
                total += Decimal(str(cell.get("actual") or 0))
        prior[(ln["section"], ln["line"])] = total
    return [{**r, "actual": q2(r["actual"] - prior.get((r["section"], r["line"]), Decimal(0)))} for r in pl_rows]


def looks_cumulative(pl_rows: list[dict], data: dict | None, period: str) -> dict:
    """A hint, never a decision: do these income and expense figures look like year-to-date rather than one month?

    Compared with the latest earlier month already in the report: year-to-date figures are almost all at least the previous
    month's and, early in the year, well above it (median ratio 1.1 or more), whereas monthly figures wander around 1.0.
    Needs at least four comparable lines. (Reedai also refuses to trust a "Closing Balance" label on its own.)
    """
    p = normalize_month(period)
    earlier = [m for m in (data or {}).get("months", []) if normalize_month(m) and month_key(m) < month_key(p or "")]
    if not p or not earlier:
        return {"likely": False, "share": None, "compared": 0, "against": None}
    prev = max(earlier, key=month_key)
    index = {(ln["section"], ln["line"]): ln for ln in (data or {}).get("lines", [])}
    ratios = []
    for r in pl_rows:
        before = Decimal(str(((index.get((r["section"], r["line"])) or {}).get("months", {}).get(prev) or {}).get("actual") or 0))
        if before > 0 and r["actual"] >= 0:
            ratios.append(r["actual"] / before)
    if len(ratios) < 4:
        return {"likely": False, "share": None, "compared": len(ratios), "against": prev}
    share = sum(1 for x in ratios if x >= Decimal("0.999")) / len(ratios)
    median = sorted(ratios)[len(ratios) // 2]
    return {"likely": share >= 0.65 and median >= Decimal("1.1"), "share": round(share, 2), "compared": len(ratios), "against": prev}


def merge_period(data: dict | None, period: str, statements: dict, tb_totals: dict, title: str = "Trial balance report",
                 basis: str = "month", fy_start: int = 1) -> dict:
    """Add one period's P&L (and its trial-balance facts for the checks) to a dataset, creating the dataset when there is none.

    ``basis="ytd"`` means the file's income and expense figures are year to date: they are converted to this month's movement.
    Loading a period again **replaces** it: figures from the earlier load on lines that are no longer in the file are cleared.
    """
    p = normalize_month(period)
    if not p:
        raise ValueError(f"{period!r} is not a month: use something like Aug-26 or 2026-08.")
    if basis not in ("month", "ytd"):
        raise ValueError("basis must be 'month' or 'ytd'")
    if not 1 <= int(fy_start) <= 12:
        raise ValueError("fy_start must be a month number from 1 to 12")
    d = copy.deepcopy(data) if data else {"title": title, "client_name": title, "currency": "", "symbol": "", "tolerance_pct": 5, "lines": []}
    rows = to_monthly(statements["pl"], d, p, int(fy_start)) if basis == "ytd" else statements["pl"]
    lines = d.setdefault("lines", [])
    for ln in lines:                                                      # clear this period first: a re-load must not leave old figures behind
        cell = (ln.get("months") or {}).get(p)
        if cell:
            cell["actual"] = 0
            if not Decimal(str(cell.get("budget") or 0)):
                del ln["months"][p]
    index = {(ln["section"], ln["line"]): ln for ln in lines}
    for row in rows:
        ln = index.get((row["section"], row["line"]))
        if ln is None:
            ln = {"line": row["line"], "section": row["section"], "group": row["group"], "months": {}}
            lines.append(ln)
            index[(row["section"], row["line"])] = ln
        ln.pop("actual", None)
        ln.pop("budget", None)
        ln.setdefault("months", {})
        ln["months"][p] = {"actual": row["actual"], "budget": (ln["months"].get(p) or {}).get("budget", 0)}
    d["months"] = sorted({*(d.get("months") or []), p}, key=month_key)
    income = sum((r["actual"] for r in rows if r["section"] == "income"), Decimal(0))
    expense = sum((r["actual"] for r in rows if r["section"] == "expense"), Decimal(0))
    d.setdefault("tb_periods", {})[p] = {
        "tb": {"debit": tb_totals["debit"], "credit": tb_totals["credit"]}, "balance_sheet": {k: statements["balance_sheet"][k] for k in ("assets", "liabilities", "equity")},
        "bs_lines": statements.get("bs_lines", []), "mapped": statements["mapped"], "unmapped": statements["unmapped"], "unmapped_value": statements["unmapped_value"],
        "unmapped_accounts": statements.get("unmapped_accounts", []), "basis": basis, "period_profit": q2(income - expense),
        "depreciation": q2(sum((r["actual"] for r in rows if r["section"] == "expense" and (r.get("group") or "").lower() == "depreciation"), Decimal(0)))}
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
        clean = {_norm(n): {"section": m["section"], "group": m.get("group", ""), "line": m.get("line") or n, **({"net": True} if m.get("net") else {})}
                 for n, m in mapping.items() if m.get("section") in SECTIONS}
        if not clean:
            return 0
        with self._lock:
            cur = self.get()
            cur.update(clean)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(f"{self.path.name}.{uuid.uuid4().hex}.tmp")
            tmp.write_text(json.dumps(cur, indent=1, sort_keys=True), encoding="utf-8")
            replace(tmp, self.path)
        return len(clean)
