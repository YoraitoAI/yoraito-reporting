# yoraito-reporting — Vertical Slice Plan

## Overview

Build an open-source financial reporting & analytics platform (alternative to Fathom, Syft).
Uses yoraito-core for all infrastructure. Studies reedai for reporting patterns.
Follows the same vertical-slice pattern as yoraito-expenses.

## Tech Stack (from yoraito-core + yoraito-expenses patterns)

- **Language:** Python 3.11+
- **Framework:** FastAPI (daemon) + React (web UI)
- **Storage:** Parquet + DuckDB (via yoraito_core.storage.SnapshotStore)
- **Money:** Decimal (via yoraito_core.money)
- **LLM:** BYOAI (via yoraito_core.llm.LLM, from_env, chat_json)
- **MCP:** yoraito_core.mcp (server, audit, boundary, daemon)
- **Connectors:** yoraito_core.connectors (QBO, Xero, Zoho, NetSuite, Sage, Tally)
- **UI components:** @yoraito/ui (BarChart, LineChart, DataGrid, AppShell, etc.)
- **Charting:** ECharts (Apache 2.0) via echarts-for-react (MIT) for drill-down
- **PDF export:** reportlab (BSD)
- **Excel export:** openpyxl (MIT)
- **PPTX export:** python-pptx (MIT)
- **Testing:** pytest
- **Packaging:** hatchling, yoraito-core as editable dependency
- **License:** AGPL-3.0-only

## Dependency on yoraito-core

```toml
[project]
name = "yoraito-reporting"
version = "0.1.0.dev0"
description = "Open-source financial reporting and analytics. KPI dashboards, trend analysis, board packs, MIS generation."
license = "AGPL-3.0-only"
requires-python = ">=3.11"
dependencies = [
    "yoraito-core",
    "fastapi>=0.115",
    "uvicorn>=0.30",
    "python-multipart>=0.0.9",
    "duckdb>=1.0",
    "pyarrow>=15.0",
    "openpyxl>=3.1",
    "reportlab>=4.0",
    "python-pptx>=0.6",
]

[project.optional-dependencies]
charts = ["echarts>=5.0"]
dev = ["pytest>=8", "httpx>=0.27"]

[project.scripts]
yoraito-reporting = "yoraito_reporting.cli:main"
yoraito-reporting-mcp = "yoraito_reporting.mcp_server:main"

[tool.uv.sources]
yoraito-core = { path = "../yoraito-core", editable = true }
```

## Reference repos (study patterns, don't fork)

1. **yoraito-core** — https://github.com/YoraitoAI/yoraito-core (shared infrastructure, connectors, storage, LLM, MCP, consolidation, money, paths)
2. **yoraito-expenses** — https://github.com/YoraitoAI/yoraito-expenses (vertical slice pattern, event log, Parquet snapshots, daemon, CLI, OCR pipeline)
3. **yoraito-tax** — https://github.com/YoraitoAI/yoraito-tax (report generation with reportlab, LLM integration, web UI, MCP server)
4. **reedai** — https://github.com/YoraitoAI/reedai (MIS builder, executive summary, budget analysis, report pack, lake queries, head mapping)
5. **@yoraito/ui** — npm package (BarChart, LineChart, DataGrid, AppShell, Calendar, ChatPanel, FileDrop)

## Core capabilities to reuse (don't rebuild)

### From yoraito-core (all already built):

| Core module | Capability | How to use in reporting |
|-------------|-----------|------------------------|
| `connectors.*.reports` | Trial balance, P&L, balance sheet, AR/AP aging, GL rows, report cell rows | Import and call directly |
| `connectors.*.connector` | Pull data from accounting platforms | Use for data ingestion |
| `consolidation.consolidate` | Consolidated trial balance, consolidated P&L | Import and call |
| `consolidation.reports` | Consolidated P&L cells, balance sheet cells, write_consolidation | Import and call |
| `consolidation.chart` | Standard chart of accounts (36 accounts, 11 sections), validate_chart, DEFAULT_CHART | Import and use |
| `consolidation.fx` | FX conversion, RateBook, load/set/delete fx rates | Import and use |
| `consolidation.group` | Group management, member snapshots | Import and use |
| `consolidation.mapping` | Account mapping between entities | Import and use |
| `consolidation.suggest` | Auto-suggest account mappings | Import and use |
| `ledger` | Dataset schemas, AMOUNT, RATE, CLASSIFICATIONS, DATASETS registry, to_table | Register new reporting datasets |
| `storage` | SnapshotStore (Parquet read/write) | Store report data |
| `llm` | LLM class, from_env(), chat(), chat_json() | AI-powered report generation |
| `mcp` | Server, audit, boundary, daemon | MCP server scaffold |
| `money` | Decimal money handling, parse_amount, round_money | Financial calculations |
| `paths` | app_dir(), storage_root() | File paths |
| `oauth` | OAuth flow, sealed tokens | Connector authentication |
| `secretstore` | Keychain access | Store credentials |
| `mapping` | Account mapping utilities | Map accounts across systems |

### From reedai (study patterns, don't fork):

| reedai module | What it does | Adapt for yoraito-reporting? | Effort saved |
|---------------|-------------|---------------------------|-------------|
| `loader.py` | MIS workbook → standard schema (Excel → structured data) | ✅ Yes — Excel ingestion pattern | 3 days |
| `mapping.py` | Config-driven head-to-line mapping (Tally heads → MIS lines) | ✅ Yes — config-driven report line mapping | 3 days |
| `budget.py` | Budget-vs-actuals analysis | ✅ Yes — budget analysis logic | 2 days |
| `revenue.py` | Revenue budget vs actual + FX variance decomposition | ✅ Yes — revenue analysis | 2 days |
| `executive_summary.py` | Auto-generated executive summary | ✅ Yes — executive summary generation | 2 days |
| `report_pack.py` | Markdown + JSON report pack (self-contained) | ✅ Yes — report pack generation | 2 days |
| `query_engine.py` | Rule-based budget chatbot → upgrade to LLM | ⚠️ Partial — upgrade to LLM | 1 week |
| `builder.py` | MIS workbook builder (10 sheets) | ⚠️ Partial — adapt for configurable sheets | 1 week |
| `analysis.py` | Analysis logic | ⚠️ Partial — client-specific, generalize | 3 days |
| `reports.py` | Saved report CRUD (SQL definitions) | ✅ Yes — ad-hoc report definitions | 2 days |
| `lake.py` | DuckDB queries against Parquet | ✅ Yes — SQL query engine pattern | 3 days |

**Total effort saved: ~3 weeks** by studying reedai's patterns.

### Exclude from reedai (not reporting):
- `pipeline.py` (monthly close) → yoraito-close
- `provisions.py`, `depreciation.py`, `tax.py` → yoraito-close
- `payments.py`, `payroll.py` → yoraito-payables / expenses
- `tally.py` (Tally connector) → already in yoraito-core connectors
- Client-specific folder structure → product-generic

## Development Roadmap (Vertical Slices)

Each slice is a complete, testable PR that builds on the previous one. Follow the yoraito-expenses pattern: domain logic first, then storage, then API, then polish.

### Slice 0: Scaffold (Day 1-2)
**Goal:** Project skeleton with core integration, tests passing.

**Files to create:**
- `pyproject.toml` (as specified above)
- `src/yoraito_reporting/__init__.py` (version string)
- `src/yoraito_reporting/__main__.py` (entry point)
- `src/yoraito_reporting/paths.py` (app_dir, storage_root from core)
- `src/yoraito_reporting/schemas.py` (Parquet datasets: report_cells, kpi_definitions, saved_reports, report_packs, report_lineage, mis_mappings)
- `src/yoraito_reporting/conftest.py` (pytest fixtures: tmp_path, monkeypatch YORAITO_HOME)
- `tests/conftest.py`
- `tests/test_schemas.py` (verify datasets register in core)

**Pattern to follow:** yoraito-expenses Slice 0 (see https://github.com/YoraitoAI/yoraito-expenses)

**Acceptance criteria:**
- `pip install -e .` works with yoraito-core as editable dependency
- `pytest tests/` passes (at least 1 test)
- Datasets register in `yoraito_core.ledger.DATASETS` without conflict

**Reference:** yoraito-expenses `pyproject.toml`, `paths.py`, `schemas.py`, `conftest.py`

---

### Slice 1: Domain core — Money + Report state machine (Day 3-4)
**Goal:** Pure logic for report generation, money handling, KPI calculations. No storage, no I/O.

**Files to create:**
- `src/yoraito_reporting/money.py` — reuse core's money, add reporting-specific: percentage change, variance, margin calculations
- `src/yoraito_reporting/kpi.py` — KPI definitions, formula evaluation, KPI categories
- `src/yoraito_reporting/states.py` — report lifecycle state machine (draft → generating → ready → published)
- `src/yoraito_reporting/policy.py` — report access policy (who can view/edit/publish)
- `tests/test_money.py` — money calculations
- `tests/test_kpi.py` — KPI formula evaluation
- `tests/test_states.py` — state machine transitions

**Patterns to follow:**
- yoraito-expenses `money.py` (Decimal, banker's rounding)
- yoraito-expenses `states.py` (explicit transition table, raises on invalid transitions)
- yoraito-expenses `policy.py` (pure functions, no I/O)

**Acceptance criteria:**
- All money calculations use Decimal, never float
- KPI formulas evaluate correctly (e.g., "revenue - expenses", "revenue / total_assets")
- State machine refuses invalid transitions
- All tests pass

**Reference:** yoraito-expenses `money.py`, `states.py`, `policy.py`

---

### Slice 2: Event log + Report service (Day 5-7)
**Goal:** Full report lifecycle: create → generate → publish → archive. Event log as source of truth.

**Files to create:**
- `src/yoraito_reporting/events.py` — append-only, hash-chained event log (copy pattern from yoraito-expenses)
- `src/yoraito_reporting/service.py` — report service with create, generate, publish, archive, list, get
- `src/yoraito_reporting/replay.py` — replay events to reconstruct report state
- `tests/test_events.py` — event log integrity
- `tests/test_service.py` — full report lifecycle tests

**Patterns to follow:**
- yoraito-expenses `events.py` (hash-chained JSONL, verify command)
- yoraito-expenses `service.py` (replay pattern, Actor, NotFound exceptions)
- yoraito-expenses `snapshots.py` (project events to Parquet)

**Acceptance criteria:**
- Create report → generate → publish → archive lifecycle works
- Event log verifies integrity (SHA-256 chain)
- Report state is replay of events
- All tests pass

**Reference:** yoraito-expenses `events.py`, `service.py`, `snapshots.py`

---

### Slice 3: Parquet snapshots (Day 8-9)
**Goal:** Project report state to Parquet for SQL queries and other tools.

**Files to create:**
- `src/yoraito_reporting/snapshots.py` — project events to Parquet datasets (report_cells, kpi_definitions, saved_reports, report_packs, report_lineage, mis_mappings)
- `tests/test_snapshots.py` — queryable and idempotent snapshots

**Patterns to follow:**
- yoraito-expenses `snapshots.py` (project function, `_ts`, `_date` helpers)
- yoraito-core `storage.SnapshotStore` (write, read, query)

**Acceptance criteria:**
- Snapshots are queryable via DuckDB
- Sync is idempotent (same input → same output)
- Foreign currency keeps rate and base amount
- All tests pass

**Reference:** yoraito-expenses `snapshots.py`, `test_snapshots.py`

---

### Slice 4: Query engine + Data ingestion (Day 10-12)
**Goal:** DuckDB query engine against Parquet, data ingestion from yoraito-core connectors.

**Files to create:**
- `src/yoraito_reporting/query.py` — DuckDB query engine (from reedai lake pattern)
- `src/yoraito_reporting/ingest.py` — ingest data from core connectors (trial balance, P&L, balance sheet, aging)
- `src/yoraito_reporting/mappings.py` — config-driven head-to-line mapping (from reedai mapping.py)
- `tests/test_query.py` — query engine tests
- `tests/test_ingest.py` — ingestion tests

**Patterns to follow:**
- reedai `lake.py` (DuckDB against Parquet, available periods, cached queries)
- reedai `mapping.py` (config-driven head-to-line mapping)
- yoraito-core `connectors.*.reports` (trial balance, P&L, balance sheet, aging)
- yoraito-core `connectors.*.connector` (pull data from accounting platforms)

**What to reuse from core:**
```python
from yoraito_core.connectors.quickbooks.reports import trial_balance_rows, flatten
from yoraito_core.connectors.tally.reports import trial_balance_rows, profit_and_loss_cells, balance_sheet_cells
from yoraito_core.connectors.xero.reports import trial_balance_rows, report_cell_rows
from yoraito_core.connectors.zoho.reports import trial_balance_rows, profit_and_loss_cells, balance_sheet_cells
from yoraito_core.connectors.netsuite.reports import trial_balance_rows, profit_and_loss_cells, balance_sheet_cells
from yoraito_core.connectors.sage.reports import trial_balance_rows, profit_and_loss_cells, balance_sheet_cells
from yoraito_core.consolidation.consolidate import consolidated_trial_balance, consolidated_profit_and_loss
from yoraito_core.consolidation.reports import profit_and_loss_cells, balance_sheet_cells, write_consolidation
```

**Acceptance criteria:**
- Can ingest trial balance from any connector
- Can query data via DuckDB SQL
- Head mapping works (config-driven)
- All tests pass

**Reference:** reedai `lake.py`, `mapping.py`; yoraito-core `connectors/*/reports.py`

---

### Slice 5: KPI engine + Dashboard data (Day 13-15)
**Goal:** KPI definitions, formula evaluation, KPI dashboard data.

**Files to create:**
- `src/yoraito_reporting/kpi_engine.py` — KPI definitions, formula evaluation (SQL expressions), categories
- `src/yoraito_reporting/dashboard.py` — KPI dashboard data aggregation
- `tests/test_kpi_engine.py` — KPI formula evaluation tests

**Patterns to follow:**
- yoraito-expenses `kpi.py` (if exists) or build from scratch
- reedai `budget.py` (budget-vs-actuals analysis)
- reedai `revenue.py` (revenue budget vs actual + FX variance)

**KPI formula examples:**
- Revenue: `SELECT SUM(value_amount) FROM report_cells WHERE row_label = 'Total Income'`
- Gross Margin: `revenue - cogs` / `revenue`
- Net Income: `revenue - cogs - operating_expenses - other_expenses + other_income`
- Current Ratio: `current_assets / current_liabilities`

**Acceptance criteria:**
- KPI formulas evaluate correctly
- Budget-vs-actuals works
- Variance calculation (actual vs budget, YoY, prior period)
- All tests pass

**Reference:** reedai `budget.py`, `revenue.py`; Fathom's KPI features

---

### Slice 6: Executive summary + Report pack (Day 16-17)
**Goal:** Auto-generated executive summary and report pack (markdown + JSON).

**Files to create:**
- `src/yoraito_reporting/executive_summary.py` — auto-generate from financial data (from reedai pattern)
- `src/yoraito_reporting/report_pack.py` — markdown + JSON report pack (from reedai pattern)
- `tests/test_executive_summary.py` — executive summary tests
- `tests/test_report_pack.py` — report pack tests

**Patterns to follow:**
- reedai `executive_summary.py`
- reedai `report_pack.py` (markdown + JSON, self-contained)

**Acceptance criteria:**
- Executive summary generates from financial data
- Report pack is markdown + JSON
- All data derived from lake (no AI-generated numbers)
- All tests pass

**Reference:** reedai `executive_summary.py`, `report_pack.py`

---

### Slice 7: Daemon + CLI + Docker (Day 18-19)
**Goal:** Local daemon, CLI commands, Docker packaging.

**Files to create:**
- `src/yoraito_reporting/daemon.py` — FastAPI daemon (from yoraito-expenses pattern)
- `src/yoraito_reporting/cli.py` — CLI commands (serve, verify, ingest, query, report, kpi)
- `src/yoraito_reporting/__main__.py` — entry point
- `docker-compose.yml`
- `Dockerfile`
- `tests/test_daemon.py` — daemon endpoint tests

**Patterns to follow:**
- yoraito-expenses `daemon.py` (FastAPI, LocalGuard, endpoints)
- yoraito-expenses `cli.py` (argparse, subcommands)
- yoraito-expenses `__main__.py` (entry point)

**CLI commands:**
- `yoraito-reporting serve` — run daemon
- `yoraito-reporting ingest <file>` — ingest data from accounting platform
- `yoraito-reporting query <sql>` — run ad-hoc SQL
- `yoraito-reporting kpi <name>` — get KPI value
- `yoraito-reporting report <kind>` — generate report (mis, board_pack, executive_summary, report_pack)
- `yoraito-reporting verify` — verify data integrity

**Acceptance criteria:**
- Daemon starts and serves endpoints
- CLI commands work
- Docker build succeeds
- All tests pass

**Reference:** yoraito-expenses `daemon.py`, `cli.py`, `__main__.py`, `docker-compose.yml`

---

### Slice 8: MIS workbook builder (Day 20-21)
**Goal:** Generate MIS workbooks (Excel) from financial data.

**Files to create:**
- `src/yoraito_reporting/mis_builder.py` — MIS workbook builder (from reedai builder.py pattern)
- `src/yoraito_reporting/mis_mappings.py` — config-driven head-to-line mapping (from reedai mapping.py)
- `tests/test_mis_builder.py` — MIS generation tests

**Patterns to follow:**
- reedai `builder.py` (10 sheets: income, expenses, balance sheet, cash flow, ratios, etc.)
- reedai `mapping.py` (config-driven head-to-line mapping)
- openpyxl for Excel generation

**Acceptance criteria:**
- Generates valid Excel workbook
- Configurable sheets (income, expenses, balance sheet, cash flow, ratios)
- Head mapping works (config-driven)
- All tests pass

**Reference:** reedai `builder.py`, `mapping.py`; openpyxl docs

---

### Slice 9: Board pack generation (Day 22-23)
**Goal:** Generate board packs (PDF + PowerPoint) with charts and commentary.

**Files to create:**
- `src/yoraito_reporting/board_pack.py` — board pack generator (PDF via reportlab, PPTX via python-pptx)
- `src/yoraito_reporting/charts.py` — chart generation (ECharts config → image)
- `tests/test_board_pack.py` — board pack generation tests

**Patterns to follow:**
- yoraito-tax `report.py` (reportlab PDF generation)
- python-pptx for PowerPoint
- ECharts for chart generation (Apache 2.0)

**Acceptance criteria:**
- Generates valid PDF
- Generates valid PPTX
- Charts embedded in slides
- AI commentary (LLM proposes, human approves)
- All tests pass

**Reference:** yoraito-tax `report.py`; python-pptx docs; ECharts docs

---

### Slice 10: Data lineage (Day 24-25)
**Goal:** Track data lineage from KPI → account → transaction → source document.

**Files to create:**
- `src/yoraito_reporting/lineage.py` — lineage tracking (record source for each KPI value)
- `tests/test_lineage.py` — lineage tests

**Patterns to follow:**
- yoraito-core `ledger` (source_ref on every row)
- yoraito-core `trace` (trace IDs)

**Acceptance criteria:**
- Every KPI value has a source_ref
- Can drill down from KPI → account → transaction → source document
- All tests pass

**Reference:** yoraito-core `ledger.py` (source_ref), yoraito-core `trace.py`

---

### Slice 11: AI integration (Day 26-27)
**Goal:** AI-powered queries, auto-commentary, anomaly detection.

**Files to create:**
- `src/yoraito_reporting/ai.py` — AI integration (natural language queries, auto-commentary, anomaly detection)
- `tests/test_ai.py` — AI integration tests (mock LLM)

**Patterns to follow:**
- yoraito-tax `llm.py` (get_llm_call pattern)
- yoraito-core `llm.py` (LLM class, from_env, chat_json)
- yoraito-expenses `proposals.py` (AI proposes, code executes)

**AI capabilities:**
- Natural language queries: "What was our revenue last month?" → SQL query → result
- Auto-commentary: LLM generates observations on financial data
- Anomaly detection: LLM identifies unusual patterns
- Report generation: LLM generates narrative sections

**Acceptance criteria:**
- AI queries return correct SQL results
- Auto-commentary generates from financial data
- Anomaly detection identifies outliers
- All tests pass (mock LLM)

**Reference:** yoraito-tax `llm.py`, yoraito-core `llm.py`, yoraito-expenses `proposals.py`

---

### Slice 12: MCP server + skills (Day 28-29)
**Goal:** MCP server exposing reporting tools for AI agents.

**Files to create:**
- `src/yoraito_reporting/mcp_server.py` — MCP server (from yoraito-core mcp scaffold)
- `tests/test_mcp.py` — MCP tool tests

**MCP tools:**
- `reporting.kpi_dashboard` — get KPI values for a period
- `reporting.trend_analysis` — get trend data for a metric
- `reporting.board_pack` — generate board pack (PDF/PPTX)
- `reporting.mis_workbook` — generate MIS workbook (Excel)
- `reporting.executive_summary` — generate executive summary
- `reporting.report_pack` — generate markdown + JSON report pack
- `reporting.query` — run ad-hoc SQL against the data lake
- `reporting.saved_reports` — CRUD for saved report definitions
- `reporting.lineage` — get data lineage for a KPI
- `reporting.compare_entities` — multi-entity comparison

**Patterns to follow:**
- yoraito-tax `mcp_server.py` (MCP tool registration)
- yoraito-core `mcp.server`, `mcp.audit`, `mcp.boundary`, `mcp.daemon`
- yoraito-expenses `mcp_server.py`

**Acceptance criteria:**
- MCP server starts and serves tools
- All tools return correct data
- AI boundary rules enforced
- All tests pass

**Reference:** yoraito-tax `mcp_server.py`, yoraito-core `mcp/`

---

### Slice 13: Web UI (Day 30-32)
**Goal:** React web UI with KPI dashboard, report builder, board pack viewer.

**Files to create:**
- `src/yoraito_reporting/web/app.py` — FastAPI web app (from yoraito-expenses pattern)
- `src/yoraito_reporting/web/static/index.html` — React SPA
- `tests/test_web.py` — web endpoint tests

**UI components (from @yoraito/ui):**
- AppShell (sidebar, header, content area)
- KpiCard (KPI display)
- DataGrid (sortable, paginated table)
- BarChart, LineChart (charts)
- Calendar (month selector)
- FileDrop (file upload)
- ChatPanel (AI chat)

**Additional UI (from reedai patterns):**
- KpiCard with animated count-up (from reedai)
- TrendChart with ECharts (from reedai, upgrade to ECharts)
- VarianceBars (from reedai)
- FinRow (clickable rows with active highlighting)
- ScheduleDrilldown (side panel for drill-down)

**Acceptance criteria:**
- Web UI loads and displays KPI dashboard
- Charts render correctly
- Drill-down works (click → detail panel)
- All tests pass

**Reference:** yoraito-expenses `web/app.py`, `web/static/index.html`; reedai frontend; @yoraito/ui

---

### Slice 14: README + docs + demo (Day 33-34)
**Goal:** Documentation, demo video, publish.

**Files to create:**
- `README.md` — product README with features, setup, usage
- `docs/` — user guide, API docs
- `LICENSE` — AGPL-3.0-only
- `.gitignore`

**Acceptance criteria:**
- README is clear and complete
- Demo video script exists
- Published to GitHub

**Reference:** yoraito-expenses README, yoraito-tax README

---

## Summary

| Slice | Name | Days | Tests (est.) | Key deliverable |
|-------|------|------|-------------|-----------------|
| 0 | Scaffold | 1-2 | 1+ | Project skeleton, core integration |
| 1 | Domain core | 3-4 | 10+ | Money, KPI, state machine |
| 2 | Event log + service | 5-7 | 15+ | Full report lifecycle |
| 3 | Parquet snapshots | 8-9 | 5+ | Queryable snapshots |
| 4 | Query engine + ingestion | 10-12 | 10+ | DuckDB queries, connector data |
| 5 | KPI engine + dashboard | 13-15 | 10+ | KPI formulas, budget analysis |
| 6 | Executive summary + report pack | 16-17 | 5+ | Auto-generated summaries |
| 7 | Daemon + CLI + Docker | 18-19 | 5+ | Runnable daemon, CLI |
| 8 | MIS workbook builder | 20-21 | 5+ | Excel MIS generation |
| 9 | Board pack generation | 22-23 | 5+ | PDF + PPTX board packs |
| 10 | Data lineage | 24-25 | 5+ | Source tracking |
| 11 | AI integration | 26-27 | 5+ | LLM-powered queries |
| 12 | MCP server + skills | 28-29 | 10+ | AI agent access |
| 13 | Web UI | 30-32 | 5+ | React dashboard |
| 14 | README + docs + demo | 33-34 | — | Launch ready |

**Total: ~34 days (~7 weeks)**
**Estimated tests: 80+**

## Key principles (from yoraito-expenses)

1. **AI proposes, code executes** — LLM suggests, human confirms, code executes
2. **No AI-generated numbers** — every number from code/SQL
3. **Event log as source of truth** — append-only, hash-chained
4. **Parquet snapshots** — read-optimized projection
5. **Money is Decimal** — never float, banker's rounding
6. **Pure functions for control rules** — tested before anything built on them
7. **Evidence trail** — every action has a source
8. **Vertical slices** — each PR is complete, testable, builds on previous
9. **Reuse core** — don't rebuild what core provides
10. **Study reedai** — adapt patterns, don't fork

## Open-source dependencies (all permissive — no licence issues)

| Dependency | License | Purpose |
|-----------|---------|---------|
| yoraito-core | MIT | Shared infrastructure |
| fastapi | MIT | Web framework |
| uvicorn | BSD | ASGI server |
| duckdb | MIT | Query engine |
| pyarrow | Apache 2.0 | Parquet read/write |
| openpyxl | MIT | Excel generation |
| reportlab | BSD | PDF generation |
| python-pptx | MIT | PowerPoint generation |
| echarts | Apache 2.0 | Charting (drill-down) |
| echarts-for-react | MIT | React wrapper for ECharts |
| pytest | MIT | Testing |
| httpx | BSD | HTTP client for tests |
| @yoraito/ui | MIT | Shared React components |
| @tanstack/react-table | MIT | Headless tables |

## What NOT to build (use existing)

| Don't build | Use instead |
|-------------|-------------|
| Trial balance, P&L, balance sheet | yoraito-core connectors (all 6) |
| AR/AP aging | yoraito-core connectors (all 6) |
| Multi-entity consolidation | yoraito-core consolidation module |
| FX conversion | yoraito-core consolidation.fx |
| Standard chart of accounts | yoraito-core consolidation.chart (DEFAULT_CHART) |
| Money handling (Decimal) | yoraito-core money |
| Storage (Parquet + DuckDB) | yoraito-core storage (SnapshotStore) |
| LLM integration | yoraito-core llm (LLM, from_env, chat_json) |
| MCP server scaffold | yoraito-core mcp (server, audit, boundary, daemon) |
| Auth/OAuth | yoraito-core oauth, secretstore |
| Paths | yoraito-core paths (app_dir, storage_root) |
| MIS workbook builder | Study reedai builder.py, adapt |
| Executive summary | Study reedai executive_summary.py, adapt |
| Budget analysis | Study reedai budget.py, adapt |
| Report pack | Study reedai report_pack.py, adapt |
| Query engine | Study reedai lake.py, adapt |
| Head mapping | Study reedai mapping.py, adapt |
| Charting | ECharts (Apache 2.0) + @yoraito/ui |
| PDF generation | reportlab (BSD, already in yoraito-tax) |
| Excel generation | openpyxl (MIT, already in yoraito-core) |
| PowerPoint generation | python-pptx (MIT) |
EOF
echo "Vertical slice plan written"