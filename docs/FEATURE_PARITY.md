# Feature Parity: yoraito-reporting vs Fathom

Legend: ✅ Implemented | ⚠️ Partial | ❌ Not implemented

## Analysis

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| KPI Analysis (track metrics) | ⚠️ | 19 default KPIs (not 50+); custom KPIs via formula builder ✅ |
| Profitability Analysis | ✅ | profitability.py |
| Cash Flow Analysis | ✅ | cash_flow_analysis.py |
| Growth Analysis | ✅ | trend.py |
| Trend Analysis (chart over time, comparatives) | ✅ | trend.py + moving averages + anomaly detection |
| Goalseek (scenario analysis) | ✅ | goalseek.py |
| Divisional Analysis (classes/locations/departments) | ✅ | divisional.py |
| Variance Analysis (budget/target/prior period) | ✅ | variance.py + variance_engine.py + persisted variances |
| Financial KPIs (50+) | ⚠️ | 19 default; custom via formula builder |
| Non-financial KPIs (employee/operational) | ⚠️ | non_financial.py (basic) |
| Custom KPIs (formula builder) | ✅ | evaluate_formula (AST, Decimal) |
| Formula builder (reference accounts/headings/KPIs) | ⚠️ | References named metrics only; no account/heading refs yet |
| KPI alerts | ✅ | kpi_alerts.py |
| KPI library (central, reusable) | ✅ | KPI_REGISTRY |
| Targets | ⚠️ | KPI.target stored; no evaluation logic |
| Monthly/quarterly/yearly | ✅ | period parsing via core period |
| Compare (multiple companies) | ✅ | comparison.py |
| Rank (multiple companies across KPIs) | ✅ | rank_entities |
| Presentation mode | ✅ | presentation.py |

## Reporting

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Report Editor (drag-and-drop) | ⚠️ | report_editor.py + web UI |
| Content Library (90+ charts/tables/statements) | ✅ | content_library.py (121 items) |
| Charts (90+ types) | ⚠️ | Bar + line (matplotlib PNG); ECharts config dicts |
| Commentary (text) | ✅ | executive_summary, report_pack, board_pack commentary |
| Auto-text placeholders | ✅ | auto_text.py |
| Report templates (ready-made + custom) | ⚠️ | templates.py (5 templates) |
| Custom templates | ⚠️ | templates.py (5 templates) |
| Scheduled reports | ⚠️ | scheduled_reports.py (module) |
| Branded reports (cover pages, brand) | ⚠️ | branded_reports.py (module) |
| Financial statements (summary/detailed) | ✅ | statements.py (P&L, BS, CF) |
| Print & digital (online/offline PDF) | ✅ | board_pack PDF via reportlab |
| Share access (email) | ⚠️ | sharing.py (module) |
| Access control (granular permissions) | ⚠️ | policy.py basic roles (view/edit/publish) |
| Report storage | ✅ | Parquet snapshots |
| Month/quarter/year periods | ✅ | period parsing |
| Portrait/landscape | ✅ | board_pack.py (page_size + orientation) |
| A4/US Letter | ✅ | board_pack.py (page_size + orientation) |
| Export to Excel | ✅ | MIS workbook (openpyxl via core) |
| Export to PDF | ✅ | board_pack PDF |
| Presentation mode | ✅ | presentation.py |
| Comments | ⚠️ | comments.py (module) |
| Variance reporting (actual vs budget/YoY) | ✅ | variance + variance_engine |
| Forward-looking (forecast/projections in reports) | ⚠️ | forecast.py (linear only); not integrated into reports |
| Bulk edit | ❌ | Not built |
| Observation (auto comments based on rules) | ⚠️ | observation.py (module) |
| Notifications | ⚠️ | notifications.py (module) |
| Draft reports | ✅ | states (draft→published) |

## Cash Flow Forecasting

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Three-way forecasting (P&L, BS, CF) | ⚠️ | forecast_engine.py (basic three-way) |
| Scenario-based planning | ⚠️ | goalseek.py (basic) |
| Driver-based forecasting | ⚠️ | forecast.py (linear) |
| Rolling forecasts | ⚠️ | rolling_forecast.py |
| Business Roadmap | ❌ | Not built |
| Auditability (audit trail) | ✅ | hash-chained event log |
| Microforecasts | ❌ | Not built |
| Integrated reporting (forecast in reports) | ⚠️ | forecast exists, not in reports |
| Assumptions (notes) | ⚠️ | assumptions.py |
| Long-term forecasting (up to 36 months) | ⚠️ | forecast.py (configurable periods) |
| Quick Start (Smart Prediction) | ❌ | Not built |
| Forecast from a budget | ❌ | Not built |
| Consolidated forecasting | ❌ | Not built |
| View-only access | ⚠️ | sharing.py (module) |

## Consolidation

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Consolidated financial reporting (300 entities) | ⚠️ | consolidation_service.py (wraps core) |
| Multi-system (Xero, QBO, MYOB, Excel) | ⚠️ | Core connectors exist; ingest wired |
| Multi-currency (95+ currencies) | ⚠️ | Core fx exists; consolidation_service wraps |
| Eliminations (inter-company) | ⚠️ | Core has it; not wired into reporting UI |
| Adjustments | ✅ | Neeraj's adjustments.py |
| Custom exchange rates | ⚠️ | Core has it; not wired into reporting UI |
| Consolidated budgets | ⚠️ | consolidated_budgets.py |
| Side-by-side financials | ✅ | comparison.py |
| Custom Chart of Accounts | ⚠️ | Core standard_chart exists; not wired |
| Quick sync | ❌ | Not built |
| Consolidated reports | ❌ | Not built |
| Group forecasting | ❌ | Not built |
| Non-financial consolidation | ⚠️ | non_financial_consolidation.py (basic) |

## Group Benchmarking

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Compare companies within group | ✅ | comparison.py |
| Percentile ranking | ✅ | benchmarking.py |
| Benchmark group segmentation | ⚠️ | benchmarking.py (basic) |
| Privacy/anonymity | ⚠️ | benchmarking.py (anonymize) |
| Rank tool | ✅ | rank_entities |

## Insights Dashboard

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| Monitor, identify, engage | ❌ | Not built |
| Portfolio management (multi-company) | ❌ | Not built |
| Alerts dashboard (downward trends) | ⚠️ | kpi_alerts + insights (basic) |
| KPI tracking across groups | ⚠️ | insights.py (basic) |

## AI / Commentary

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| AI-generated report commentary | ✅ | draft_commentary (DeepSeek V4.1) |
| Auto-text placeholders | ✅ | auto_text.py |
| Commentary writer | ⚠️ | Basic (no full writer UI) |
| NL→SQL queries | ✅ | run_nl_query |
| Anomaly detection | ✅ | detect_anomalies (z-score) |

## KPIs and Metrics

| Fathom Feature | yoraito-reporting | Notes |
|---|---|---|
| KPI tracking | ✅ | KPI dashboard |
| KPI glossary | ⚠️ | glossary field in KPI, no UI |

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
| MCP Server | ✅ | 15 tools registered |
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