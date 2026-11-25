# reedai vs yoraito-reporting: what was missing, what was built

`docs/prds/yoraito-reporting-enhanced.md` names reedai as the reference for reporting patterns ("study and adapt, don't fork").
Reading reedai's code against this repo showed the adoption had stopped at the names: several modules here share a reedai
module's *title* but implement a fraction of it.

## Compared module by module

| reedai module | What it really does | yoraito-reporting before | Now |
|---|---|---|---|
| `budget.py` | Budget-file import (finds the header row and name column in untidy files, skips subtotals/capex, merges repeated descriptions); propose-then-confirm matching | `variance.budget_vs_actuals`: subtract two numbers per key | `budget.py`: favourable/adverse by section, tolerance, `unbudgeted`, ranked drivers, month/quarter/YTD aggregation, `parse_budget_workbook`, `propose_matches`, `apply_budget` |
| `analysis.py` | % of revenue, MoM deltas, run-rate, variance drivers per group | `trend.py` growth only | `analysis.py` |
| `revenue.py` | Revenue variance split into volume and FX | nothing (listed as a gap in `FEATURE_PARITY.md`) | `revenue_fx.py` (`volume + fx == total`, tested as an identity) |
| `checks.py` | Reliability battery: TB balances, tie-outs, unmapped ratio, spikes; severity; critical gate | nothing | `checks.py` (+ balance-sheet equation, duplicate lines, budget coverage) |
| `executive_summary.py` | Summary from KPIs; deterministic fallback when no LLM | fixed list of lines | `executive_summary.narrative()`: says if each variance is good or bad for profit, names the biggest drag and help, flags unbudgeted lines. Same input, same text |
| `builder.py` | The MIS workbook the team actually sends | `mis_builder` dumps rows into sheets | `mis_report.py`: Summary, P&L with **live formulas**, Drivers, % of revenue, FX, Checks |
| `review.py`, `comments.py` | Approve/reject/comment with audit trail | `service.py` has draft/publish only | `review.py`: submit/approve/reject/reopen, comments, four-eyes flag, critical gate, stale approval detection, in a hash-chained log |
| `Overview.jsx`, `Checks.jsx`, `Review.jsx`, `ProfitLoss.jsx`, `LineDetail.jsx` | KPI cards, variance bars, check list, review screen, P&L with line drill-down | dashboard only | the `/insights` app: Overview, P&L with a line drill-down drawer, Analysis, Checks, Reports, Review |
| `App.jsx`, `Sidebar.jsx`, `Topbar.jsx` | App shell: collapsible sidebar with icons filtered by role, period picker, units dropdown, loading/error/empty states | none | the same shell: sidebar, period and units in the top bar, role-aware navigation |
| `auth.py`, `LoginScreen.jsx`, `AuthContext.jsx`, `AdminUsers.jsx` | Login gate, PBKDF2 hashes, server-side sessions, roles, user admin, expired-session handling | no login | `auth.py` + login screen + Users and My account pages (admin / approver / preparer / viewer) |
| `DataView.jsx`, `budget.py` upload | Upload data and a budget workbook; propose-then-confirm matching | none | Data page: saved datasets (sample seeded), CSV upload, paste JSON, Excel budget import |
| `tb_importer.py`, `tb_layout_detect.py`, `mapping.py`, `mapping_suggester.py`, `Unmapped.jsx` | Upload a trial balance, detect its layout from the header text, map ledgers to MIS lines (propose, human confirms), list the unmapped, build P&L and balance sheet | `ingest_trial_balance` stored JSON rows (through `yoraito-core`), `mappings.py` had five keyword rules; no upload page, no pipeline | `trial_balance.py` (layouts, Dr/Cr, title and total rows), `tb_mapping.py` (rules, saved choices, statements, period merge), Data -> Trial balance -> MIS |
| `balance_sheet.py`, `cashflow.py` | Balance sheet and an indirect cash flow built from the trial balances of two months | none | `cashflow.py`, the Balance sheet and Cash flow pages (the unexplained difference is shown, not hidden) |
| `Reports.jsx` | A canvas of chart tiles (bar, line, area, stacked, donut/pie) with lines you choose, by month | a table and a text block | Reports page: monthly trend, profit bridge, donuts, group and cost charts, FX chart, plus your own chart tiles |

## Deliberately NOT brought over

Multi-client login/roles/Postgres, Tally connector, payroll, provisions, depreciation, tax, payments workflow, month-end checklist
and email-approval links. They belong to reedai's close and payables products (the PRD assigns them to `yoraito-close` and
`yoraito-payables`) or need a server and accounts that this local-first tool does not have.

## Design decisions

* **Everything numeric is `Decimal`** and leaves the API as an exact string. No LLM anywhere in the new code.
* **The new modules do not import `yoraito_core`.** That keeps them testable in isolation; `web/insights.py` is a self-contained
  router mounted by `web/app.py`.
* **Favourable/adverse is judged for profit.** Income above budget is favourable, expenses above budget are adverse.
* **A critical check closes the sign-off gate**: unbalanced trial balance, balance sheet that does not balance, a profit or
  profit-after-tax that does not tie out, or more than 30% of accounts unmapped.
* **An approval does not outlive its numbers.** A decision records a hash of the data; if the data later differs the report
  shows as pending again and says why.
* **Sign-in and roles**: the person acting on a review is the signed-in user, never a typed name. Approving needs the approver (or admin) role; submitting needs preparer (or admin).
* **Four eyes is enforced, not just reported**: a report must be submitted before it can be approved, and the approver cannot be the person who submitted it.
* **Reviews are about saved data.** The review endpoints take a report id (`<dataset>:<months>`) and load that saved dataset on the server; the request cannot supply the numbers being approved. Adding next month's figures does not undo an approval of this month.
* **Concurrent edits**: saving a dataset, or adding a month to it, with an out-of-date copy is refused with a 409 rather than overwriting someone else's change.

## Not done / not verified

* `yoraito-core` was not available where this was written, so the 22 existing test modules that import it could not be run
  and the existing React bundle (which needs `@yoraito/ui`) was not rebuilt. The new code was tested without them (see the
  new `tests/test_budget.py`, `test_analysis_fx_checks.py`, `test_review_and_mis.py`, `test_insights_api.py`) and the real
  `web/app.py` was booted against a throwaway stub of `yoraito_core` to confirm the router is mounted. Run the full suite
  with `yoraito-core` checked out as a sibling before merging.
* The new screens are a separate app at `/insights`, not tabs in the React app, for the reason above.
* The trial balance importer reads CSV and `.xlsx` only (not Tally XML or old `.xls`). A file is one month (movement for income and expense accounts, closing balance for the rest) or, if you say so, **year to date**, which is converted using the financial-year start month you choose.
* **Not brought over from reedai (still missing)**: supporting schedules (fixed assets, prepayments, accruals), manual adjustments/journals, reconciliation of the MIS against a reference workbook, the month-end checklist, a question-and-answer screen grounded in the figures, email approval links, a compliance calendar and the multi-client switcher.
* **The cash flow reconciles by construction when both months' trial balances balance**, because it is derived from two balance sheets. A non-zero "not explained" figure therefore means a month does not balance, a ledger is unplaced, or the profit used differs from the profit in that month's file; it is a diagnostic, shown rather than hidden.
* The cash flow treats fixed-asset movement net of depreciation as investing, "Fixed assets" as the group name for them, and a group named "Loans" as financing: ledgers placed in other groups are treated as working capital.
* The ledger-to-MIS rules are generic English keywords plus the account-code convention; they are a starting point, which is why every ledger is shown for confirmation.
* Custom chart tiles are saved in the browser (per dataset), not on the server.
* **Sessions are in memory**: restarting the server signs everyone out. There is no password-reset email; an admin resets a password on the Users page.
* The new login protects `/insights` and its API only; the older dashboard's endpoints are unchanged.
* Reedai's multi-client switching, Tally connector, payroll and month-end checklist are still not brought over (see above).
* CLI and MCP tools for the new features are not added.
* The Excel workbook uses formulas; they calculate when opened in Excel (the file has no cached values).
