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
| `Overview.jsx`, `Checks.jsx`, `Review.jsx` | KPI cards, variance bars, check list, review screen | dashboard only | `/insights` page |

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
* There are no user accounts, so a reviewer name is whatever is typed. The page and the docs say so.

## Not done / not verified

* `yoraito-core` was not available where this was written, so the 22 existing test modules that import it could not be run
  and the existing React bundle (which needs `@yoraito/ui`) was not rebuilt. The new code was tested without them (see the
  new `tests/test_budget.py`, `test_analysis_fx_checks.py`, `test_review_and_mis.py`, `test_insights_api.py`) and the real
  `web/app.py` was booted against a throwaway stub of `yoraito_core` to confirm the router is mounted. Run the full suite
  with `yoraito-core` checked out as a sibling before merging.
* The new screens are a separate page at `/insights`, not tabs in the React app, for the reason above.
* CLI and MCP tools for the new features are not added.
* The Excel workbook uses formulas; they calculate when opened in Excel (the file has no cached values).
