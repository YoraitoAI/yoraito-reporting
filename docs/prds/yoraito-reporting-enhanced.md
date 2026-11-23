# Enhanced yoraito-reporting PRD — Expanded Scope

## What changed from original PRD

### 1. Wider product positioning
**Original:** "Alternative to Fathom, Syft, Spotlight Reporting" (narrow)
**Enhanced:** "Financial Reporting & Analytics Platform" — covers KPI dashboards, trend analysis, board packs, MIS generation, budget-vs-actuals, executive summaries, report packs, ad-hoc SQL reporting, and data lineage. Not just a dashboard tool — a full reporting engine.

### 2. Sources of capabilities to reuse

#### Primary source: yoraito-core (use everything it provides)

yoraito-core is the shared foundation. yoraito-reporting should import and use its capabilities directly, not rebuild them.

**Reporting data (from connectors — already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `connectors.*.reports` | Trial balance, P&L, balance sheet, AR/AP aging, GL rows, report cell rows | Import and call directly |
| `connectors.*.connector` | Pull data from accounting platforms | Use for data ingestion |
| `connectors.*.pull` | Report parsing (QBO report JSON → flat rows) | Use for report ingestion |
| `connectors.tally.reports` | Month-end dates, fiscal year start, trial balance rows, P&L cells, balance sheet cells, aging summary/detail | Import and call directly |
| `connectors.quickbooks.reports` | Column metadata, flatten report, trial balance rows, report cell rows, general ledger columns, check balance sheet | Import and call directly |
| `connectors.xero.reports` | Period end, flatten, report cell rows, trial balance rows, journal rows, aging cells | Import and call directly |
| `connectors.zoho.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |
| `connectors.netsuite.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |
| `connectors.sage.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |

**Consolidation (multi-entity — already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `consolidation.consolidate` | Consolidated trial balance, consolidated P&L | Import and call |
| `consolidation.reports` | Consolidated P&L cells, balance sheet cells, write_consolidation | Import and call |
| `consolidation.chart` | Standard chart of accounts (36 accounts, 11 sections), validate_chart, DEFAULT_CHART | Import and use |
| `consolidation.fx` | FX conversion, RateBook, load/set/delete fx rates | Import and use |
| `consolidation.group` | Group management, member snapshots | Import and use |
| `consolidation.mapping` | Account mapping between entities | Import and use |
| `consolidation.suggest` | Auto-suggest account mappings | Import and use |
| `consolidation.eliminations` | Intercompany eliminations | Import and use |

**Infrastructure (already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `ledger` | Dataset schemas, AMOUNT, RATE, CLASSIFICATIONS, DATASETS registry, to_table | Register new reporting datasets |
| `storage` | SnapshotStore (Parquet read/write) | Store report data |
| `llm` | LLM class, from_env(), chat(), chat_json() | AI-powered report generation |
| `mcp` | Server, audit, boundary, daemon | MCP server scaffold |
| `money` | Decimal money handling, parse_amount, round_money | Financial calculations |
| `paths` | app_dir(), storage_root() | File paths |
| `oauth` | OAuth flow, sealed tokens | Connector authentication |
| `secretstore` | Keychain access | Store credentials |
| `connectors.base` | Connector protocol, CompanySettings, FullSyncRequired | Implement new connectors |
| `mapping` | Account mapping utilities | Map accounts across systems |

#### Secondary source: reedai (study patterns, don't fork)

reedai has reporting-specific patterns that core doesn't have. Study and adapt:

| reedai module | What it does | Adapt for yoraito-reporting? |
|---------------|-------------|---------------------------|
| `loader.py` | MIS workbook → standard schema (Excel → structured data) | ✅ Yes — Excel ingestion pattern |
| `mapping.py` | Config-driven head-to-line mapping (Tally heads → MIS lines) | ✅ Yes — config-driven report line mapping |
| `budget.py` | Budget-vs-actuals analysis | ✅ Yes — budget analysis logic |
| `revenue.py` | Revenue budget vs actual + FX variance decomposition | ✅ Yes — revenue analysis |
| `executive_summary.py` | Auto-generated executive summary | ✅ Yes — executive summary generation |
| `report_pack.py` | Markdown + JSON report pack (self-contained) | ✅ Yes — report pack generation |
| `query_engine.py` | Rule-based budget chatbot → upgrade to LLM | ⚠️ Partial — upgrade to LLM |
| `builder.py` | MIS workbook builder (10 sheets) | ⚠️ Partial — adapt for configurable sheets |
| `analysis.py` | Analysis logic | ⚠️ Partial — client-specific, generalize |
| `reports.py` | Saved report CRUD (SQL definitions) | ✅ Yes — ad-hoc report definitions |
| `lake.py` | DuckDB queries against Parquet | ✅ Yes — SQL query engine pattern |

**Exclude from reedai (not reporting):**
- `pipeline.py` (monthly close) → yoraito-close
- `provisions.py`, `depreciation.py`, `tax.py` → yoraito-close
- `payments.py`, `payroll.py` → yoraito-payables / expenses
- `tally.py` (Tally connector) → already in yoraito-core connectors
- Client-specific folder structure → product-generic

**Effort saved by studying reedai: ~2-3 weeks** (mostly in MIS workbook builder, executive summary, report pack, and budget analysis patterns).

### 3. Expanded feature set

#### A. Core reporting (from yoraito-core connectors — already built)
- Trial balance by month (all 6 connectors)
- P&L (profit and loss) by period with section grouping
- Balance sheet as of date
- AR/AP aging (summary + detail)
- General ledger rows with section path
- Opening/closing balances
- FX variance decomposition

#### B. MIS generation (from reedai patterns)
- MIS workbook builder (configurable sheets: income, expenses, balance sheet, cash flow, ratios)
- Head mapping (config-driven: accounting heads → MIS lines)
- Executive summary (auto-generated from financial data)
- Report pack (markdown + JSON payload, self-contained)
- Ad-hoc report definitions (saved SQL queries against the data lake)

#### C. KPI dashboards (original PRD + @yoraito/ui)
- KPI cards (revenue, expenses, net income, cash, margins)
- Trend charts (BarChart, LineChart from @yoraito/ui)
- Budget-vs-actuals (from reedai budget.py)
- Period comparison (MoM, YoY, QoQ)

#### D. Board packs (original PRD)
- PDF generation (reportlab, like yoraito-tax)
- PowerPoint generation (python-pptx)
- Charts embedded in slides
- AI-generated commentary (LLM proposes, human approves)

#### E. Data lineage (original PRD)
- Every KPI traces to source transaction
- Drill-down from metric → account → transaction → source document
- Uses yoraito-core's ledger and snapshot infrastructure

#### F. Multi-entity (original PRD + yoraito-core consolidation)
- Compare portfolio companies side-by-side
- Uses yoraito-core consolidation module (already built)
- Currency conversion for multi-currency entities (already built)

#### G. AI integration (original PRD + yoraito-core LLM)
- Natural language queries ("What was our revenue last month?")
- Auto-generated executive summaries
- Anomaly detection in financial data
- Report commentary generation
- Uses LLM.chat_json() for structured extraction

#### H. Reporting from Parquet (from reedai lake pattern)
- SQL queries against Parquet datasets via DuckDB
- Available periods listing
- Cached query results
- Client/entity scoping

#### I. Cash flow forecasting
- Three-way forecasting (P&L, Balance Sheet, Cash Flow)
- Scenario-based planning (Goalseek)
- Driver-based forecasting
- Rolling forecasts
- Microforecasts (model specific events)
- Integrated reporting (include forecasts in reports)
- Assumptions (add notes)
- Long-term forecasting (up to 36 months)
- Quick Start (auto-generate from Smart Prediction)
- Forecast from budget
- Consolidated forecasting
- View-only access

#### J. KPI alerts and notifications
- KPI alerts (threshold-based notifications)
- In-app notifications (report activity)
- KPI library (centralised, apply to any company)
- Targets (set targets, evaluate performance)
- Non-financial KPIs (employee, operational data import)
- Group benchmarking (rank companies across KPIs)

#### K. Report collaboration
- Comments on reports (team/client)
- Draft reports (keep in draft until ready)
- Presentation mode (big screen sharing)
- Branded reports (custom cover pages)
- Report storage (centralised)
- Scheduled reports (auto-generate + deliver)
- Access control (granular permissions)
- Bulk edit (duplicate, move, delete multiple components)
- Observation (auto-show positive/negative comments based on rules)

### 4. Data model (expanded)

```sql
-- Core datasets (from yoraito-core connectors, already exist)
-- trial_balance, profit_and_loss, balance_sheet, ar_aging, ap_aging, general_ledger
-- consolidation: consolidated_trial_balance, consolidated_profit_and_loss, report_cells

-- New datasets for reporting
CREATE TABLE saved_reports (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,           -- sql, kpi, board_pack, mis, executive_summary
    definition JSON NOT NULL,      -- SQL, KPI config, or report template
    owner_id TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE kpi_definitions (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    name TEXT NOT NULL,
    formula TEXT NOT NULL,         -- SQL expression
    format TEXT,                   -- currency, percentage, number
    category TEXT,                 -- revenue, expense, profitability, liquidity
    source_ref TEXT
);

CREATE TABLE report_packs (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    period TEXT NOT NULL,
    kind TEXT NOT NULL,            -- mis, board_pack, executive_summary, report_pack
    content JSON NOT NULL,         -- rendered content
    generated_at TIMESTAMP,
    generated_by TEXT
);

CREATE TABLE report_lineage (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL,
    kpi_name TEXT NOT NULL,
    source_table TEXT NOT NULL,
    source_column TEXT NOT NULL,
    source_row_ref TEXT,
    value DECIMAL(18,4)
);

CREATE TABLE mis_mappings (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_head TEXT NOT NULL,     -- accounting system head
    mis_line TEXT NOT NULL,        -- MIS report line
    section TEXT NOT NULL,         -- income, expense, balance_sheet, etc.
    config JSON,                   -- additional mapping config
    source_ref TEXT
);
```

### 5. Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    yoraito-reporting                                 │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Frontend (React + @yoraito/ui)                              │    │
│  │  - KPI dashboard (BarChart, LineChart, DataGrid)              │    │
│  │  - Report builder (saved SQL queries)                        │    │
│  │  - Board pack viewer                                         │    │
│  │  - MIS workbook viewer                                       │    │
│  │  - AI chat (natural language queries)                        │    │
│  │  - AppShell (sidebar, header, content area)                  │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                              │                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Backend (Python FastAPI)                                    │    │
│  │  - Report engine (MIS, KPI, board pack, executive summary)   │    │
│  │  - Query engine (DuckDB against Parquet)                     │    │
│  │  - LLM integration (BYOAI via yoraito_core.llm)             │    │
│  │  - MCP server (yoraito_core.mcp)                            │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                              │                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Data layer (yoraito_core) — ALL already built               │    │
│  │  - Connectors (QBO, Xero, Zoho, NetSuite, Sage, Tally)      │    │
│  │  - Trial balance, P&L, balance sheet, AR/AP aging            │    │
│  │  - Consolidation (multi-entity, FX)                          │    │
│  │  - Snapshot store (Parquet)                                  │    │
│  │  - LLM (BYOAI)                                              │    │
│  │  - MCP (server, audit, boundary, daemon)                     │    │
│  │  - Money (Decimal)                                           │    │
│  │  - Paths (app_dir, storage_root)                             │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### 6. What to reuse from reedai (study, don't fork)

reedai has reporting-specific patterns that core doesn't have. These should be studied and adapted:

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

**Exclude from reedai (not reporting):**
- `pipeline.py` (monthly close) → yoraito-close
- `provisions.py`, `depreciation.py`, `tax.py` → yoraito-close
- `payments.py`, `payroll.py` → yoraito-payables / expenses
- `tally.py` (Tally connector) → already in yoraito-core connectors
- Client-specific folder structure → product-generic

### 7. What to reuse from yoraito-core (don't rebuild)

yoraito-core already provides ALL the financial data infrastructure. yoraito-reporting should import and use it directly.

**Reporting data (from connectors — already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `connectors.*.reports` | Trial balance, P&L, balance sheet, AR/AP aging, GL rows, report cell rows | Import and call directly |
| `connectors.*.connector` | Pull data from accounting platforms | Use for data ingestion |
| `connectors.tally.reports` | Month-end dates, fiscal year start, trial balance rows, P&L cells, balance sheet cells, aging | Import and call directly |
| `connectors.quickbooks.reports` | Column metadata, flatten report, trial balance rows, report cell rows, general ledger columns | Import and call directly |
| `connectors.xero.reports` | Period end, flatten, report cell rows, trial balance rows, journal rows, aging cells | Import and call directly |
| `connectors.zoho.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |
| `connectors.netsuite.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |
| `connectors.sage.reports` | Classification, ledger rows, trial balance rows, P&L cells, balance sheet cells, open items, aging | Import and call directly |

**Consolidation (multi-entity — already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `consolidation.consolidate` | Consolidated trial balance, consolidated P&L | Import and call |
| `consolidation.reports` | Consolidated P&L cells, balance sheet cells, write_consolidation | Import and call |
| `consolidation.chart` | Standard chart of accounts (36 accounts, 11 sections), validate_chart, DEFAULT_CHART | Import and use |
| `consolidation.fx` | FX conversion, RateBook, load/set/delete fx rates | Import and use |
| `consolidation.group` | Group management, member snapshots | Import and use |
| `consolidation.mapping` | Account mapping between entities | Import and use |
| `consolidation.suggest` | Auto-suggest account mappings | Import and use |
| `consolidation.eliminations` | Intercompany eliminations | Import and use |

**Infrastructure (already built):**

| Core module | Capability | How to use |
|-------------|-----------|-----------|
| `ledger` | Dataset schemas, AMOUNT, RATE, CLASSIFICATIONS, DATASETS registry, to_table | Register new reporting datasets |
| `storage` | SnapshotStore (Parquet read/write) | Store report data |
| `llm` | LLM class, from_env(), chat(), chat_json() | AI-powered report generation |
| `mcp` | Server, audit, boundary, daemon | MCP server scaffold |
| `money` | Decimal money handling, parse_amount, round_money | Financial calculations |
| `paths` | app_dir(), storage_root() | File paths |
| `oauth` | OAuth flow, sealed tokens | Connector authentication |
| `secretstore` | Keychain access | Store credentials |
| `connectors.base` | Connector protocol, CompanySettings, FullSyncRequired | Implement new connectors |
| `mapping` | Account mapping utilities | Map accounts across systems |

### 8. Expanded MCP tools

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

### 9. What we're NOT building (scope exclusions)

- Monthly close pipeline (provisioning, depreciation, tax) → yoraito-close
- Payment workflow (reimbursement, email, tracker) → yoraito-expenses / yoraito-payables
- Payroll (confidential payroll) → not in scope
- Corporate card issuance → not in scope
- ERP integration → yoraito-erp
- Tax filing → yoraito-tax
- Reconciliation → yoraito-recon
- Cap table management → yoraito-captable
- Monthly close automation → yoraito-close

### 10. Development roadmap (revised)

Phase 1: Core (2 weeks)
- Data model + Parquet schemas (reuse yoraito-core ledger)
- Connector integration (reuse yoraito-core connectors — trial balance, P&L, balance sheet, aging already built)
- Query engine (DuckDB against Parquet, from reedai lake pattern)
- Basic KPI dashboard (BarChart, LineChart from @yoraito/ui)

Phase 2: Reporting (2 weeks)
- MIS workbook builder (adapt from reedai)
- Executive summary generation
- Report pack (markdown + JSON)
- Budget-vs-actuals analysis
- Saved report definitions (CRUD)

Phase 3: Advanced (2 weeks)
- Board pack generation (PDF/PPTX)
- Data lineage
- Multi-entity comparison (reuse yoraito-core consolidation)
- Cash flow forecasting (three-way)
- Scenario planning (Goalseek)
- KPI alerts and notifications
- Report collaboration (comments, draft, presentation mode)
- AI integration (LLM-powered queries, auto-commentary)
- MCP server + skills

Phase 4: Launch (1 week)
- Web UI (React + Tailwind + @yoraito/ui)
- README + documentation
- Demo video
- Publish to GitHub

### 11. Success metrics
- 500 GitHub stars in first month
- 50 active users
- Integration with at least 3 accounting platforms (via yoraito-core connectors)

### 12. References
- **reedai**: https://github.com/YoraitoAI/reedai — MIS dashboard, monthly close, payment automation (study reporting patterns only)
- **yoraito-core**: https://github.com/YoraitoAI/yoraito-core — shared infrastructure (connectors, storage, LLM, MCP, consolidation, money, paths)
- **@yoraito/ui**: npm package — shared React components (charts, DataGrid, AppShell, Calendar)
- **yoraito-reporting PRD**: /Users/vikash/OpenWork Chat/prds/yoraito-reporting.md (original, to be enhanced)

---

## Appendix: Competitive Analysis — Fathom & Syft

### What Fathom offers (fathomhq.com)

Fathom is the market leader in financial reporting & analytics for accountants and SMBs. Key feature categories:

**Analysis:**
- KPI tracking (50+ pre-built financial KPIs + custom KPI builder)
- Profitability analysis (breakeven, margin of safety)
- Cash flow waterfall (visualise cash inflows/outflows)
- Growth analysis (compare growth metrics over time)
- Trend analysis (chart financial + non-financial data, add comparatives)
- Goalseek (scenario analysis — "how do we get there?")
- Divisional analysis (by class, location, job, department)
- Variance analysis (actual vs budget, YoY, prior period)
- Financial KPIs (50+ pre-built)
- Non-financial KPIs (employee, operational data)
- Custom KPIs (formula builder referencing accounts/KPIs)
- KPI alerts (threshold-based notifications)
- KPI library (centralised, apply to any company)
- Targets (set targets, evaluate performance)
- Monthly/quarterly/yearly analysis
- Compare (multiple companies side-by-side)
- Rank (rank companies across KPIs)
- Presentation mode (big screen sharing)

**Reporting:**
- Report editor (drag-and-drop report builder)
- Content library (ready-to-use charts, tables, financial statements)
- 90+ ready-to-use charts (customisable)
- Commentary (add observations/text)
- Auto-text (placeholders referencing latest numbers)
- Report templates (ready-made + custom save)
- Scheduled reports (auto-create + deliver)
- Branded reports (custom cover pages, brand matching)
- Financial statements (summary or detailed)
- Print & digital (any device, print-ready)
- Share access (email sharing)
- Access control (granular permissions)
- Report storage (centralised)
- Month/quarter/year periods
- Portrait/landscape, A4/US Letter
- Export to Excel/CSV, charts as images
- Export to PDF
- Presentation mode (big screen)
- Comments (team/client comments on reports)
- Variance reporting (actual vs budget, YoY)
- Forward-looking (cash flow forecasts in reports)
- Bulk edit (duplicate, move, delete multiple components)
- Observation (auto-show positive/negative comments based on rules)
- Notifications (in-app report activity)
- Draft reports (keep in draft until ready)

**Cash Flow Forecasting:**
- Three-way forecasting (P&L, Balance Sheet, Cash Flow)
- Scenario-based planning
- Driver-based forecasting
- Rolling forecasts
- Business roadmap (impact of plans on cash flow)
- Auditability (audit trail of numbers)
- Microforecasts (model specific events)
- Integrated reporting (include forecasts in reports)
- Assumptions (add notes)
- Long-term forecasting (up to 36 months)
- Quick Start (auto-generate from Smart Prediction)
- Forecast from budget
- Consolidated forecasting
- View-only access

**Consolidation:**
- Up to 300 entities
- Multi-system (Xero, QuickBooks, MYOB, Excel)
- Multi-currency (95+ currencies)
- Inter-company eliminations
- Adjustments
- Custom exchange rates
- Consolidated budgets
- Side-by-side financials
- Custom chart of accounts
- Quick sync
- Consolidated reports
- Group forecasting
- Non-financial consolidation

**AI/MCP:**
- MCP Server (connect financial data to AI)
- AI commentary writer

### What Syft Analytics offers (syftanalytics.com)

Syft (now part of Xero) is a financial reporting and analytics platform. Key features:

**Reporting:**
- Financial statements (P&L, Balance Sheet, Cash Flow, Trial Balance)
- Custom report builder
- Report templates
- Scheduled reports
- Export to Excel/PDF
- Branded reports
- Multi-entity reporting

**Analysis:**
- KPI dashboards
- Variance analysis (actual vs budget, YoY, MoM)
- Trend analysis
- Cash flow forecasting
- Industry benchmarking
- Custom KPIs
- Divisional analysis (by class, location, department)

**Consolidation:**
- Multi-entity consolidation
- Multi-currency
- Inter-company eliminations

**AI:**
- AI-powered insights
- Natural language queries

### Drill-down capability

Fathom's drill-down works as follows:
- Click on any KPI or chart data point to see underlying transaction detail
- Divisional analysis: click on a division to see its P&L breakdown
- Variance: click on variance to see which accounts drove it
- Trend: click on a month to see that month's transactions

This requires:
1. Hierarchical data model — KPI to Account to Transaction to Source document
2. Interactive charts — click handlers on chart elements
3. Detail panel — slide-out or modal showing underlying data
4. Breadcrumbs — show current drill-down path

### Open-source charting libraries for drill-down

| Library | License | Drill-down | React | Best for |
|---------|---------|-----------|-------|----------|
| ECharts | Apache 2.0 | Built-in drilldown | Via wrapper | Full-featured, reedai uses it |
| Plotly | MIT | Click events | react-plotly.js | Interactive, scientific |
| Recharts | MIT | Via onClick handlers | Native React | React apps, composable |
| Nivo | MIT | Via onClick handlers | Native React | Beautiful, D3-based |
| Tremor | Apache 2.0 | Via onClick handlers | Native React | Dashboard components |
| Chart.js | MIT | Via plugins | react-chartjs-2 | Simple, widely used |

Recommendation: Use ECharts (Apache 2.0) as the primary charting library. It has built-in drill-down, tooltips, zoom, and is already used by reedai. Wrap it in React components.

### reedai's drill-down pattern

reedai's ScheduleDrilldown.jsx demonstrates the pattern:
- Side panel opens when clicking a P&L line
- Shows period selector (one per available period)
- Shows table of schedule rows
- Fetches data via /api/schedules/for-line?line=...
- Clickable FinRow rows with active highlighting
- Tinted rows when variance > 5%

This pattern can be adapted for yoraito-reporting:
- Click on KPI to drill down to account-level detail
- Click on account to drill down to transaction-level detail
- Click on transaction to drill down to source document
- Side panel shows detail with period selector

### What Fathom does that yoraito-reporting should also do

Must-have (core to reporting):
1. KPI tracking (50+ pre-built + custom KPI builder)
2. Variance analysis (actual vs budget, YoY, prior period)
3. Trend analysis (chart over time, add comparatives)
4. Drill-down (click any number to see underlying transactions)
5. Divisional analysis (by department, location, project, class)
6. Custom KPIs (formula builder)
7. Report templates (ready-made + custom save)
8. Scheduled reports (auto-generate + deliver)
9. Export (Excel, PDF, CSV)
10. Branded reports (custom cover pages)
11. Access control (granular permissions)
12. Consolidation (multi-entity, multi-currency, eliminations)
13. Presentation mode
14. Comments on reports
15. Variance reporting (actual vs budget, YoY)
16. Draft reports
17. Cash flow forecasting (three-way)
18. Scenario planning (Goalseek)
19. KPI alerts (threshold notifications)
20. AI commentary (auto-generate observations)
21. Non-financial KPIs (employee, operational data)
22. Group benchmarking (rank companies)
23. Report storage (centralised)
24. Notifications (in-app)

Not needed (out of scope):
25. Corporate card, travel booking (different product)
26. Payment processing (different product)

### Recommended open-source charting stack

| Component | Library | License | Why |
|-----------|---------|---------|-----|
| Primary charts | ECharts | Apache 2.0 | Built-in drill-down, tooltips, zoom, 90+ chart types, already used by reedai |
| React wrapper | echarts-for-react | MIT | Thin React wrapper for ECharts |
| Dashboard KPIs | @yoraito/ui (existing) | MIT | Already built, KpiCard, DataGrid |
| Tables | @tanstack/react-table | MIT | Headless, sortable, paginated |
| PDF export | reportlab | BSD | Already used in yoraito-tax |
| Excel export | openpyxl | MIT | Already used in yoraito-core |
| PPTX export | python-pptx | MIT | For board packs |

### Drill-down architecture

Level 0: KPI Dashboard
  - Revenue, Expenses, Net Income, Cash, Margins
  - Click on "Revenue" KPI card

Level 1: Account-level detail
  - Revenue accounts: Sales, Service Revenue, Other Income
  - Click on "Sales Revenue" account

Level 2: Transaction-level detail
  - Individual transactions: invoice #1234, invoice #1235, ...
  - Click on a transaction

Level 3: Source document
  - Original invoice PDF
  - OCR result, approval chain, payment record

Implementation:
- ECharts onClick handler on chart elements
- Side panel (like reedai's ScheduleDrilldown) shows detail
- Breadcrumbs show current drill-down path
- Back button to go up one level
- Each level fetches data via MCP tool or REST API
- Data lineage stored in report_lineage table
