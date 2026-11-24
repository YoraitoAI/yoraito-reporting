# Feature Parity: yoraito-reporting vs Fathom

Legend: ✅ Implemented | ⚠️ Partial | ❌ Not implemented

## Analysis

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| KPI Analysis (track metrics) | ⚠️ | 19 default KPIs (not 50+); custom KPIs via formula builder ✅ |
| Profitability Analysis | ⚠️ | KPIs cover gross/net margin; no dedicated profitability module |
| Cash Flow Analysis | ❌ | Not built |
| Growth Analysis | ✅ | MoM/QoQ/YoY in trend.py |
| Trend Analysis (chart over time, comparatives) | ✅ | trend.py + moving averages + anomaly detection |
| Goalseek (scenario analysis) | ❌ | Not built |
| Divisional Analysis (classes/locations/departments) | ❌ | Not built |
| Variance Analysis (budget/target/prior period) | ✅ | variance.py + variance_engine.py + persisted variances |
| Financial KPIs (50+) | ⚠️ | 19 default; custom via formula builder |
| Non-financial KPIs (employee/operational) | ❌ | Schema supports but no implementation |
| Custom KPIs (formula builder) | ✅ | evaluate_formula (AST, Decimal) |
| Formula builder (reference accounts/headings/KPIs) | ⚠️ | References named metrics only; no account/heading refs yet |
| KPI alerts | ⚠️ | threshold_green/red stored; no alert trigger logic |
| KPI library (central, reusable) | ✅ | KPI_REGISTRY |
| Targets | ⚠️ | KPI.target stored; no evaluation logic |
| Monthly/quarterly/yearly | ✅ | period parsing via core period |
| Compare (multiple companies) | ✅ | comparison.py |
| Rank (multiple companies across KPIs) | ✅ | rank_entities |
| Presentation mode | ❌ | Not built |

## Reporting

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Report Editor (drag-and-drop) | ❌ | Not built (web UI is dashboard only) |
| Content Library (90+ charts/tables/statements) | ❌ | Not built |
| Charts (90+ types) | ⚠️ | Bar + line (matplotlib PNG); ECharts config dicts |
| Commentary (text) | ✅ | executive_summary, report_pack, board_pack commentary |
| Auto-text placeholders | ❌ | Not built |
| Report templates (ready-made + custom) | ❌ | Not built |
| Custom templates | ❌ | Not built |
| Scheduled reports | ❌ | Not built |
| Branded reports (cover pages, brand) | ❌ | Not built |
| Financial statements (summary/detailed) | ✅ | statements.py (P&L, BS, CF) |
| Print & digital (online/offline PDF) | ✅ | board_pack PDF via reportlab |
| Share access (email) | ❌ | Not built |
| Access control (granular permissions) | ⚠️ | policy.py basic roles (view/edit/publish) |
| Report storage | ✅ | Parquet snapshots |
| Month/quarter/year periods | ✅ | period parsing |
| Portrait/landscape | ❌ | Not built |
| A4/US Letter | ❌ | Not built |
| Export to Excel | ✅ | MIS workbook (openpyxl via core) |
| Export to PDF | ✅ | board_pack PDF |
| Presentation mode | ❌ | Not built |
| Comments | ❌ | Not built |
| Variance reporting (actual vs budget/YoY) | ✅ | variance + variance_engine |
| Forward-looking (forecast/projections in reports) | ⚠️ | forecast.py (linear only); not integrated into reports |
| Bulk edit | ❌ | Not built |
| Observation (auto comments based on rules) | ❌ | Not built |
| Notifications | ❌ | Not built |
| Draft reports | ✅ | states (draft→published) |

## Cash Flow Forecasting

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Three-way forecasting (P&L, BS, CF) | ❌ | forecast.py is linear only; no three-way |
| Scenario-based planning | ❌ | Not built |
| Driver-based forecasting | ❌ | Not built |
| Rolling forecasts | ❌ | Not built |
| Business Roadmap | ❌ | Not built |
| Auditability (audit trail) | ✅ | hash-chained event log |
| Microforecasts | ❌ | Not built |
| Integrated reporting (forecast in reports) | ❌ | Not built |
| Assumptions (notes) | ❌ | Not built |
| Long-term forecasting (up to 36 months) | ❌ | Not built |
| Quick Start (Smart Prediction) | ❌ | Not built |
| Forecast from a budget | ❌ | Not built |
| Consolidated forecasting | ❌ | Not built |
| View-only access | ❌ | Not built |

## Consolidation

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Consolidated financial reporting (300 entities) | ❌ | Not wired (core consolidation available) |
| Multi-system (Xero, QBO, MYOB, Excel) | ⚠️ | Core connectors exist; not wired into reporting |
| Multi-currency (95+ currencies) | ⚠️ | Core fx exists; not wired |
| Eliminations (inter-company) | ⚠️ | Core consolidation has eliminations; not wired |
| Adjustments | ❌ | Not built |
| Custom exchange rates | ⚠️ | Core fx RateBook exists; not wired |
| Consolidated budgets | ❌ | Not built |
| Side-by-side financials | ✅ | comparison.py |
| Custom Chart of Accounts | ⚠️ | Core standard_chart exists; not wired |
| Quick sync | ❌ | Not built |
| Consolidated reports | ❌ | Not built |
| Group forecasting | ❌ | Not built |
| Non-financial consolidation | ❌ | Not built |

## Group Benchmarking

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Compare companies within group | ✅ | comparison.py |
| Percentile ranking | ❌ | Not built |
| Benchmark group segmentation | ❌ | Not built |
| Privacy/anonymity | ❌ | Not built |
| Rank tool | ✅ | rank_entities |

## Insights Dashboard

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Monitor, identify, engage | ❌ | Not built |
| Portfolio management (multi-company) | ❌ | Not built |
| Alerts dashboard (downward trends) | ❌ | Not built |
| KPI tracking across groups | ⚠️ | KPI dashboard (single entity) |

## AI / Commentary

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| AI-generated report commentary | ✅ | draft_commentary (LLM) |
| Auto-text placeholders | ❌ | Not built |
| Commentary writer | ⚠️ | Basic (no full writer UI) |
| NL→SQL queries | ✅ | run_nl_query |
| Anomaly detection | ✅ | detect_anomalies (z-score) |

## KPIs and Metrics

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| KPI tracking | ✅ | KPI dashboard |
| KPI glossary | ❌ | Not built |

## Integrations

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| QuickBooks | ⚠️ | Core connector exists; not wired into reporting |
| Xero | ⚠️ | Core connector exists; not wired |
| MYOB | ❌ | Not in core |
| Excel import | ⚠️ | ingest_trial_balance exists; no Excel parser in reporting |
| Google Sheets | ❌ | Not built |

## MCP Server

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| MCP Server | ✅ | 12 tools registered |
| AI boundary (no AI numbers) | ✅ | Enforced (code computes, LLM drafts) |

## Summary

- **Implemented:** ~25% of Fathom's feature set
- **Partial:** ~20%
- **Not implemented:** ~55%

### Critical gaps (must build for parity)
1. Report Editor (drag-and-drop) + Content Library (90+ components)
2. 50+ KPIs (currently 19)
3. Cash Flow Analysis
4. Three-way forecasting (not just linear)
5. Consolidation wiring (multi-entity, multi-currency, eliminations)
6. Group Benchmarking (percentile ranking, segmentation)
7. Insights Dashboard (portfolio management, alerts)
8. Auto-text placeholders
9. Report templates (ready-made + custom)
10. Branded reports
11. Scheduled reports
12. Share access / access control (granular)
13. Presentation mode
14. Comments on reports
15. Observation (auto comments based on rules)
16. Notifications
17. Non-financial KPIs
18. Divisional Analysis
19. Goalseek
20. KPI glossary
21. 90+ chart types (currently 2)
22. Portrait/landscape, A4/Letter
23. Comments
24. Non-financial consolidation

### What we have that Fathom doesn't
- Open source (no per-entity fees)
- Full data lineage (drill-down KPI→transaction→source)
- Local-first (no cloud upload)
- Evidence packs (hash-chained, verifiable ZIP)
- MCP server for AI agents
- AI proposes, code executes (no AI numbers)