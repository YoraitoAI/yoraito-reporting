# Can the platform produce an accountant's MIS pack from a raw trial balance?

This compares the platform with a real monthly MIS pack prepared by an accountant (16 sheets, about 8,700 formulas) for a services
firm that keeps its books in Tally. The pack itself is not in the repository (it is a client's file); this note records what it
contains, what was measured, and what is and is not built.

## The honest answer

**Before this work: no.** The platform refused the accountant's own trial balance file ("could not find the table"), because it is a
multi-month Tally export with a header split over three rows. It also had no place to record the hand-made adjustments an accountant
applies, and it produced one statement per month rather than the month-by-month pack.

**Now: the statements are reproduced, the supporting schedules are not.**

| Measured against the accountant's own Summary sheets (5 months) | Result |
|---|---|
| Read the raw Tally trial balance (5 months in one file) | yes, in about 3 seconds |
| Ledgers placed in income / expense / asset / liability / equity with no human input | 187 of 189 from the group path, the rest by name |
| Total income | equal in all 5 months |
| Profit after tax | equal in all 5 months (to the rupee) |
| Total assets | equal to the rupee in 2 months; the other 3 differ only by small debit balances of the tax-deducted-at-source ledgers that the accountant nets into "statutory dues" (use the **Net** box on those ledgers) |
| Partners' contribution (equity) | equal |
| Months where the raw trial balance balances | 4 of 5; the fifth is out by the accountant's own manual plug to retained earnings (record it as an **adjusting entry**) |

## Update: reading the accountant's Mapped TB sheet

The accountant's **Mapped TB** sheet is his cleaned trial balance: every P&L row is already at his reporting-line level, and a Codes
column carries his own mapping (a GL code, or the reporting line a balance-sheet ledger belongs to, such as "GST Input tax credit").
The platform now reads it directly: when a workbook has several trial-balance sheets it chooses the one with a Codes column and offers a
picker; a text code becomes the reporting line of that ledger (a GL number does not); ledgers named like retained earnings or profit
appropriation are always equity; and a **Net** choice made once (a tax provision netted against advance tax) is remembered, so the next
month's raw trial balance reuses it.

Measured on the accountant's workbook, default settings plus three Net choices, no adjusting entry needed:

| | Result against his Summary sheets (5 months) |
|---|---|
| Months that balance as read | 5 of 5 |
| Ledgers placed with no human input | 176 of 176 (27 by his codes, 145 by group path, 4 by name) |
| Total income | equal in all 5 months |
| Profit after tax | equal in all 5 months |
| Partners' equity | equal (within 1 rupee of rounding) |
| Total assets | equal in 3 months; April and July differ by 3,757 and 416 (small TDS debit balances: tick **Net** on those ledgers) |

Not reproduced: his partners' roll-forward lines (they depend on a typed "share of profits paid"), and the hard-coded plugs inside his
Summary formulas.

## What a trial balance does and does not contain

A trial balance is the ledger balances at the end of a month. Everything below comes from it, by code:

* the P&L (month by month, year to date), the balance sheet, the indirect cash flow, margins, working-capital days, liquidity and leverage;
* the checks (does it balance, does the balance sheet balance, is every ledger placed).

It does **not** carry, and the pack therefore needs as separate input:

| Needed by the pack | Why a trial balance cannot give it | Status |
|---|---|---|
| Ledger → reporting line placement | the accountant's own taxonomy | built: placed from the Tally group path, remembered, editable, **Net** switch |
| Adjusting entries (plugs, accruals, retained-earnings fix) | made in the spreadsheet, not in the books | **built**: month, ledger, side, amount, mandatory reason; stored with the report |
| Budget by line and month | a plan, not a ledger | built (Import budget) |
| Prior-year comparatives | needs last year's trial balances | not built |
| Income-tax computation (disallowances, allowances, capital gains) | tax rules and judgement | not built (needs: list of add-backs and deductions per month, tax rate) |
| Tax depreciation schedule (WDV blocks) | fixed-asset register with blocks, rates, additions by date | not built (needs: register upload) |
| Deferred tax | book value against tax value of each timing difference | not built (needs: the two above and a rate) |
| Provision movements (opening, created, reversed, paid) | the trial balance shows only closing balances | not built (needs: provision schedule or the opening balances) |
| Prepaid expense schedule | amortisation periods per item | not built |
| Revenue in a foreign currency and the exchange-rate effect | USD amounts and rates | partly built (volume / rate split exists; needs the USD inputs) |
| Partners' profit-share appropriation | an agreement, not a ledger | not built (needs: share paid per month) |
| Written commentary on variances | judgement | not built (needs: a comment box per line) |

## The pack (`mis_pack.py`)

Downloadable from **Reports → MIS pack (.xlsx)**. Sheets: Summary P&L, Summary BS (with a CHECK row that must read zero), Cash flow
(reconciled to balance-sheet cash), Metrics (cost groups as a share of revenue), P&L vs budget (when a budget is loaded),
Adjustments (who, when, why), Notes. Figures from the trial balance are values; every subtotal, total, difference, percentage and
check is a live formula so an accountant can trace it. Text from data that starts with `=` is written as text, never as a formula.

## Findings along the way (all fixed)

* The Tally group rows carry their own totals; a ledger and a group may share a name; group totals in a hand-edited file can be stale.
  The reader finds groups by arithmetic across all months at once, tolerates a stale month, and reports it.
* Two column pairs labelled with the same month (a typo in the file) were silently merged; now they are reported and read in sequence.
* Changes in investments and deposits were counted as operating cash flow; they are now investing.
* A credit balance inside an asset (accumulated depreciation) must stay netted against the asset: the gross presentation keeps it.
* The preview on the upload screen added ledgers that have no balance in the latest month.

## Next, in the order that earns the most trust

1. Fixed-asset register → tax depreciation and deferred tax.
2. Income-tax computation from a list of add-backs and deductions.
3. Provision tracker (opening, created, reversed, closing) and prepaid schedule.
4. A comment box per variance line, carried into the pack.
5. Prior-year trial balances for year-on-year columns.
6. A "compare with the accountant's pack" screen: upload their workbook and see, line by line and month by month, where this platform differs.
