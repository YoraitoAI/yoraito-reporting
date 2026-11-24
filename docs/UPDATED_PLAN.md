# yoraito-reporting — Updated Build Plan (post-audit)

## Honest status of slices 0–14

| Slice | Claimed | Reality | Remaining work |
|---|---|---|---|
| 0 Scaffold | Done | Done | — |
| 1 Domain core | Done | Done | — |
| 2 Events + service | Done | Done | — |
| 3 Snapshots | Done | Done | — |
| 4 Query + ingest | Done | Done | — |
| 5 KPI engine | Done | Done (KPIs + variance) | Budget-vs-actual storage, trend analysis |
| 6 Exec summary + pack | Done | Done (basic) | Richer narrative, charts in pack |
| 7 Daemon + CLI + Docker | Done | Done | — |
| 8 MIS builder | Done | Done (multi-sheet) | Configurable templates, head mapping UI |
| 9 Board packs | Done | Done (PDF/PPTX + charts) | Templates, AI commentary (wired) |
| 10 Lineage | Done | Partial | Full KPI→account→transaction→source drill-down, persisted |
| 11 AI integration | Done | Partial | NL→SQL (done), commentary (done), anomaly (done) — needs richer |
| 12 MCP server | Done | Partial | Full tool set, boundary enforcement |
| 13 Web UI | Done | Partial | Report builder, drill-down, multi-entity view |
| 14 README/docs | Done | Done | — |

## Remaining vertical slices (to reach PRD parity)

### Slice A: Trend Analysis Engine (priority 1)
**Goal:** Time-series analysis, moving averages, anomaly detection, MoM/YoY/QoQ.
**Files:** `trend.py`, `tests/test_trend.py`
**Patterns:** reedai analysis.py, yoraito-core period.py
**Acceptance:**
- Time series for any KPI over N periods
- Moving averages (3m, 6m, 12m)
- MoM, QoQ, YoY growth rates
- Anomaly detection (z-score, configurable threshold)
- All tests pass

### Slice B: Variance Engine + Storage (priority 1)
**Goal:** Actual vs budget/prior-year/forecast with persisted variance table.
**Files:** `variance_engine.py`, `tests/test_variance_engine.py`
**Patterns:** reedai budget.py, revenue.py
**Acceptance:**
- Variance table schema in snapshots
- Actual vs budget, prior year, forecast, prior period
- Variance % calculations
- Budget-vs-actuals aggregation by account/period
- All tests pass

### Slice C: Financial Statements (priority 2)
**Goal:** Generate P&L, Balance Sheet, Cash Flow from report_cells.
**Files:** `statements.py`, `tests/test_statements.py`
**Patterns:** core connectors reports, reedai builder.py
**Acceptance:**
- P&L statement from report_cells
- Balance sheet from report_cells
- Cash flow statement (indirect method)
- Summary and detailed modes
- All tests pass

### Slice D: Multi-Entity Comparison (priority 2)
**Goal:** Compare portfolio companies side-by-side, ranking.
**Files:** `comparison.py`, `tests/test_comparison.py`
**Patterns:** core consolidation, reedai analysis.py
**Acceptance:**
- KPI comparison across entities
- Ranking (best/worst by metric)
- Side-by-side table
- All tests pass

### Slice E: Report Builder + Web UI (priority 3)
**Goal:** Full web UI with report builder, drill-down, multi-entity view.
**Files:** `web/app.py` (enhanced), `frontend/` (enhanced)
**Patterns:** @yoraito/ui, reedai frontend
**Acceptance:**
- Report builder (drag-and-drop sections)
- KPI dashboard with drill-down to transaction
- Multi-entity comparison view
- Charts (ECharts with drill-down)
- All tests pass

### Slice F: Data Lineage Drill-Down (priority 3)
**Goal:** Full KPI → account → transaction → source document chain.
**Files:** `lineage.py` (enhanced), `tests/test_lineage.py` (enhanced)
**Patterns:** core ledger (source_ref), trace
**Acceptance:**
- Every KPI value has source_ref
- Drill-down from KPI to transaction to source
- Persisted in report_lineage
- All tests pass

### Slice G: Forecasting (priority 4)
**Goal:** Three-way cash flow forecasting (P&L, BS, CF).
**Files:** `forecast.py`, `tests/test_forecast.py`
**Patterns:** reedai (none — build from scratch)
**Acceptance:**
- P&L forecast
- Balance sheet forecast
- Cash flow forecast (indirect)
- Assumptions/notes
- All tests pass

### Slice H: MCP Server Full (priority 4)
**Goal:** Full MCP server with all tools, AI boundary enforced.
**Files:** `mcp_server.py` (enhanced), `tests/test_mcp.py` (enhanced)
**Patterns:** core mcp (server, audit, boundary, daemon)
**Acceptance:**
- All 10 MCP tools registered and working
- AI boundary rules enforced
- Audit logging
- All tests pass

## Build order (by value)

1. **Slice A** (Trend Analysis) — core analytics, high value
2. **Slice B** (Variance Engine) — core analytics, high value
3. **Slice C** (Financial Statements) — essential for board packs
4. **Slice D** (Multi-Entity Comparison) — PE portfolio use case
5. **Slice E** (Report Builder + Web UI) — user-facing
6. **Slice F** (Lineage Drill-Down) — differentiator
7. **Slice G** (Forecasting) — advanced feature
8. **Slice H** (MCP Full) — AI agent access

## What NOT to build (use existing)
- Trial balance, P&L, balance sheet → yoraito-core connectors
- Multi-entity consolidation → yoraito-core consolidation
- FX conversion → yoraito-core consolidation.fx
- Money handling → yoraito-core money
- Storage → yoraito-core storage
- LLM → yoraito-core llm
- MCP scaffold → yoraito-core mcp
- Evidence packs → yoraito-core evidence
- Excel writing → yoraito_core.excel (already adopted)
- Currency → yoraito_core.currency (already adopted)
- Periods → yoraito_core.period (adopt next)

## Reuse scorecard
- yoraito-core money: ✅ used
- yoraito-core paths: ✅ used
- yoraito-core storage: ✅ used
- yoraito-core ledger: ✅ used
- yoraito-core excel: ✅ adopted (Slice 8)
- yoraito-core currency: ✅ adopted (Slice 4)
- yoraito-core llm: ✅ adopted (Slice 11)
- yoraito-core evidence: ✅ adopted (evidence_export)
- yoraito-core period: ⬜ not yet adopted
- yoraito-core trace: ⬜ not yet adopted
- yoraito-core mcp: ⬜ not yet adopted (using MCPServer directly)
- @yoraito/ui: ✅ used
- reedai patterns: ✅ studied (budget, revenue, lake, mapping, exec summary, report pack, builder)
EOF