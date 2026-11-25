"""Indirect cash flow, derived from two consecutive balance sheets and the period's profit (reedai's method).

Standard indirect structure:

    Operating = profit + depreciation - increase in other current assets + increase in current liabilities
    Investing = - (increase in fixed assets, net + depreciation)          # i.e. minus the purchases of fixed assets
    Financing = increase in loans + increase in equity (other than the period's profit)
    Net change in cash = Operating + Investing + Financing

and the actual change in cash is read straight from the two balance sheets. If the two disagree the difference is **shown**
as "unexplained", never hidden: it usually means the two trial balances use different bases (one month's movement against
year to date), or a ledger moved between groups.

A balance-sheet line is ``{"line", "section": "asset"|"liability"|"equity", "group", "amount", "cash": bool}`` with ``amount``
a positive balance in its own direction (assets debit-positive, liabilities and equity credit-positive). Equity lines exclude
the period's profit. Pure ``Decimal``; needs nothing from ``yoraito_core``.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Iterable

from .budget import q2, to_decimal

CASH_NAME = re.compile(r"\b(cash|bank|petty)\b", re.IGNORECASE)
# a group or line is recognised by its words, not by one exact spelling ("Loans (Liability)", "Secured loan", "Fixed Assets - Net")
LOAN_WORDS = re.compile(r"loan|borrowing|debenture|term debt|overdraft", re.IGNORECASE)
INVEST_WORDS = re.compile(r"mutual fund|\bmfu\b|\binvestments?\b|fixed deposit|term deposit|\bbonds?\b|treasury|securities", re.IGNORECASE)
FIXED_WORDS = re.compile(r"fixed asset|plant|machinery|equipment|furniture|vehicle|building|property|intangible|capital work", re.IGNORECASE)


def _text(x: dict) -> str:
    return f"{x.get('group') or ''} {x.get('line') or ''}"


def is_cash(line: dict) -> bool:
    return bool(line.get("cash")) or (line.get("section") == "asset" and bool(CASH_NAME.search(str(line.get("line", "")))))


def _total(lines: Iterable[dict], pick) -> Decimal:
    return sum((to_decimal(x["amount"]) for x in lines if pick(x)), Decimal(0))


def _delta(prev: list[dict], cur: list[dict], pick) -> Decimal:
    return _total(cur, pick) - _total(prev, pick)


def indirect_cash_flow(prev: list[dict], cur: list[dict], profit, depreciation=0, prev_tb_profit=None, cur_tb_profit=None) -> dict:
    """Operating, investing and financing cash flow between two balance sheets, with the actual change in cash beside it.

    ``prev_tb_profit`` / ``cur_tb_profit`` are the profit each trial balance carried in its own income and expense accounts (not yet
    in the equity ledgers). They matter when the trial balances are month by month: last month's profit is then *closed into*
    reserves in this month's file, which is not new money from the owners and must not be counted as financing. When they are
    not given the equity ledgers are taken as they are.
    """
    profit, dep = to_decimal(profit, "profit"), to_decimal(depreciation, "depreciation")
    fixed = lambda x: x["section"] == "asset" and not is_cash(x) and bool(FIXED_WORDS.search(_text(x)))  # noqa: E731
    invest = lambda x: x["section"] == "asset" and not is_cash(x) and not fixed(x) and bool(INVEST_WORDS.search(_text(x)))  # noqa: E731
    non_cash_ca = lambda x: x["section"] == "asset" and not is_cash(x) and not fixed(x) and not invest(x)  # noqa: E731
    loans = lambda x: x["section"] == "liability" and bool(LOAN_WORDS.search(_text(x)))  # noqa: E731
    cur_liab = lambda x: x["section"] == "liability" and not loans(x)  # noqa: E731
    equity = lambda x: x["section"] == "equity"  # noqa: E731
    cash = lambda x: x["section"] == "asset" and is_cash(x)  # noqa: E731

    d_wc_assets, d_cur_liab = _delta(prev, cur, non_cash_ca), _delta(prev, cur, cur_liab)
    d_fixed, d_loans, d_equity = _delta(prev, cur, fixed), _delta(prev, cur, loans), _delta(prev, cur, equity)
    d_invest = _delta(prev, cur, invest)
    operating = profit + dep - d_wc_assets + d_cur_liab
    investing_assets = -(d_fixed + dep)
    investing = investing_assets - d_invest                                          # money put into (or taken out of) investments and deposits is investing, not operating
    closed = (to_decimal(cur_tb_profit, "profit") - to_decimal(prev_tb_profit, "profit") - profit) if prev_tb_profit is not None and cur_tb_profit is not None else Decimal(0)
    financing = d_loans + d_equity + closed                         # the closing of earlier profit into reserves is not a cash flow
    net = operating + investing + financing
    actual = _delta(prev, cur, cash)
    rows = [
        {"label": "Profit for the period", "amount": q2(profit), "section": "operating"},
        {"label": "Add back depreciation", "amount": q2(dep), "section": "operating"},
        {"label": "Change in receivables, stock and other current assets", "amount": q2(-d_wc_assets), "section": "operating"},
        {"label": "Change in payables and other current liabilities", "amount": q2(d_cur_liab), "section": "operating"},
        {"label": "Purchase of fixed assets", "amount": q2(investing_assets), "section": "investing"},
        *([{"label": "Investments and deposits: purchase (-) / redemption (+)", "amount": q2(-d_invest), "section": "investing"}] if d_invest else []),
        {"label": "Change in loans", "amount": q2(d_loans), "section": "financing"},
        {"label": "Change in equity (capital, drawings, reserves)", "amount": q2(d_equity), "section": "financing"},
        *([{"label": "Less: earlier profit moved into reserves (already cash last month)", "amount": q2(closed), "section": "financing"}] if closed else []),
    ]
    return {"rows": rows, "operating": q2(operating), "investing": q2(investing), "financing": q2(financing), "net_change": q2(net),
            "opening_cash": q2(_total(prev, cash)), "closing_cash": q2(_total(cur, cash)), "actual_change": q2(actual), "unexplained": q2(actual - net)}


def tb_profit(entry: dict) -> Decimal:
    """The profit a trial balance carried in its own income and expense accounts: its equity total less the equity ledgers."""
    ledgers = sum((to_decimal(x["amount"]) for x in entry.get("bs_lines", []) if x.get("section") == "equity"), Decimal(0))
    return to_decimal((entry.get("balance_sheet") or {}).get("equity", 0)) - ledgers
