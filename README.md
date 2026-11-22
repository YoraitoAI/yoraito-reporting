# PRD: yoraito-reporting

## Overview

**Product:** yoraito-reporting
**Alternative to:** Fathom, Syft, Spotlight Reporting
**Category:** Financial Reporting & Analytics
**License:** MIT (open source)
**Status:** Draft
**Target Release:** v1.0.0

## Product Vision

yoraito-reporting is an open-source financial reporting tool that reads from accounting systems or spreadsheets, generates KPI dashboards, trend analysis, and board packs with full data lineage. No per-entity fees. No cloud upload. No data leaving the machine.

## Primary Value Proposition

- **No Per-Entity Fees:** Free and open source. Fathom/Syft charge $40-100/month per entity.
- **Full Data Lineage:** Every KPI traces to source transactions. Drill-down from metric to transaction.
- **Board Pack Generation:** One-click PDF/PowerPoint board packs with charts and commentary.
- **Multi-Entity:** Compare portfolio companies side-by-side.
- **Local-First:** Financial data stays on your machine.
- **AI Integration:** Embedded AI agent works with any model (local or cloud). AI proposes, code executes.

## AI Integration (Embedded AI Agent)

### What is the AI Agent?

The AI agent is the embedded intelligence layer that ships with every Yoraito micro-solution. AI helps users interact with the tool through natural language, proposes actions, explains results, and guides workflows.

### Model Flexibility

The AI agent works with **whatever model the user has configured**:
- **Local models:** Ollama, MLX (Apple Silicon), vLLM, llama.cpp
- **Cloud models:** OpenAI, Anthropic, Google, OpenRouter, or any OpenAI-compatible endpoint
- **No model lock-in:** The user chooses. AI adapts to the model's capabilities.

### AI Boundary (Non-Negotiable)

- **AI proposes, code executes.** The AI agent never calculates numbers.
- **No AI-generated numbers.** Every number comes from code/SQL, not the LLM.
- **Human approval for writes.** AI can propose writes but a human must approve.
- **Evidence trail.** Every AI action is logged with input, proposed action, approval status, execution result.
- **Fallback:** If no model is configured, AI features are disabled but the app works normally.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         YORAITO-REPORTING ARCHITECTURE                      │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌───────────────────────┐
  │ Accounting System     │
  │ (QBO/Xero/CSV/Excel)  │
  └───────────┬───────────┘
              │ Import / Sync
              ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│               LOCAL RUNTIME (Python FastAPI)                                │
│                                                                             │
│ ┌───────────────────┐    ┌────────────────────┐    ┌─────────────────────┐ │
│ │ Data Ingestion    │    │ KPI Engine         │    │ Trend Analyzer      │ │
│ │ (parse + validate)│    │ (revenue, margin)  │    │ (MoM, YoY, QoQ)     │ │
│ └───────────────────┘    └────────────────────┘    └─────────────────────┘ │
│ ┌───────────────────┐    ┌────────────────────┐    ┌─────────────────────┐ │
│ │ Variance Engine   │    │ Benchmark Engine   │    │ Board Pack Gen      │ │
│ │ (actual vs budget)│    │ (entity compare)   │    │ (PDF/PPTX)          │ │
│ └───────────────────┘    └────────────────────┘    └─────────────────────┘ │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         LOCAL STORAGE (DuckDB on Parquet)                   │
│ path: ~/.yoraito-reporting/data/                                            │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MCP SERVER (localhost)                              │
│ Exposes reporting operations as MCP tools with skills                        │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                    ┌───────────────────┴───────────────────┐
                    ▼                                       ▼
┌──────────────────────────────────────┐┌─────────────────────────────────────┐
│ Web Dashboard (React + Tailwind)     ││ CLI / MCP Client                    │
│ (Browser-based, local)               ││ (Claude, Cursor, OpenCode)          │
└──────────────────────────────────────┘└─────────────────────────────────────┘
```

## User Journeys

### Journey 1: Generate a board pack
1. CFO opens yoraito-reporting
2. Selects entity (e.g., "Portfolio Company A")
3. Selects period (e.g., "Q3 2026")
4. System calculates all KPIs: revenue, margin, cash, growth, DSO, DPO
5. System generates trend charts (revenue, margin, cash over 12 months)
6. System generates variance analysis (actual vs. budget, actual vs. prior year)
7. AI drafts variance commentary
8. CFO reviews and edits commentary
9. System generates board pack (PDF with charts, tables, commentary)
10. CFO shares with PE sponsor

### Journey 2: Compare portfolio companies
1. PE sponsor opens yoraito-reporting
2. Selects 5 portfolio companies
3. System calculates KPIs for each
4. System ranks: best/worst performer by revenue growth, margin, cash
5. System generates comparison table and charts
6. Sponsor identifies: "Company C has best margin but worst growth"
7. Exports comparison for investment committee

### Journey 3: Monthly KPI review
1. Controller opens yoraito-reporting
2. Views KPI dashboard (6-8 key metrics)
3. System flags anomalies: "Revenue dropped 15% vs. prior month"
4. Controller drills down: KPI → account → transaction → source
5. Controller identifies root cause
6. Controller adds note: "Revenue drop due to one large customer churn"
7. Report saved for monthly review

### Journey 4: Variance deep-dive
1. CFO sees revenue 12% over budget
2. Opens variance analysis
3. System shows: which accounts, which periods, which entities
4. AI drafts explanation: "Over-performance driven by 3 enterprise deals closed in September"
5. CFO verifies against source data (drill-down)
6. CFO approves explanation
7. Variance commentary included in board pack

---

## Core Functional Requirements

### 1. KPI Calculation (from Fathom)
- 50+ default financial KPIs (revenue, margin, cash, growth, DSO, DPO, etc.)
- Custom KPIs (formula builder referencing accounts, headings, other KPIs)
- KPI library (central, reusable across companies)
- KPI targets and alerts (threshold-based)
- KPI importance levels
- Financial and non-financial KPIs (employee, operational data)
- KPI glossary

### 2. Analysis Tools (from Fathom)
- KPI Summary (compare KPIs to target or prior periods)
- KPI Explorer (visual overview, green/red indicators)
- Profitability Analysis
- Cash Flow Analysis
- Growth Analysis
- Trend Analysis (monthly, quarterly, yearly)
- Variance Analysis (actual vs. budget, prior period, target)

### 3. Reporting (from Fathom)
- Report Editor (intuitive, drag-and-drop)
- Content Library (90+ ready-to-use charts, tables, financial statements)
- Report templates (ready-made + custom)
- Financial statements (P&L, Balance Sheet, Cash Flow in summary or detailed)
- KPI tables and KPI trends tables
- Commentary (text + auto-text placeholders for latest numbers)
- Charts (90+ types, customizable)
- Print & digital (online or offline PDF)
- Share access (online sharing)
- Excel export (download specific tables)

### 4. Forecasting (from Fathom)
- Three-way cash flow forecasting (P&L, BS, CF)
- Integrated reporting (include forecast in reports)
- Assumptions (add notes to explain)
- Long-term forecasting

### 5. Consolidation (from Fathom)
- Multi-entity consolidation (fast & accurate)
- Consolidated group reporting (financial statements split by underlying company)
- Non-financial consolidation
- Multi-currency consolidation (exchange rate handling)
- Consolidated group budgets

### 6. Benchmarking (from Fathom)
- Group benchmarking (compare companies within a group)
- Percentile ranking
- Benchmark group segmentation
- Privacy/anonymity in benchmark groups
- Rank tool (rank benchmarked companies across all metrics)

### 7. Insights Dashboard (from Fathom)
- Monitor, identify, engage with clients
- Portfolio management (multi-company view)
- Alerts dashboard (downward trends)
- KPI tracking across groups

### 8. AI Commentary (from Fathom)
- AI-generated report commentary with full number visibility
- Auto-text (placeholders for latest numbers)
- Commentary writer

### 9. Data Lineage
- Every KPI traces to source transactions
- Drill-down: KPI → account → transaction → source file
- Lineage stored in sidecar JSON
- Queryable via MCP

### 10. Evidence
- Every report has: data source, calculation method, timestamp, hash
- Exportable evidence pack (JSON/ZIP) for audit
- Hash of every record for integrity verification

## Technical Architecture Specifications

### Technology Stack

- **Backend:** Python (FastAPI) — reporting requires complex aggregations
- **Database:** DuckDB (local, on Parquet files)
- **Charts:** Plotly (interactive) or matplotlib (static)
- **PDF Export:** ReportLab or WeasyPrint
- **PowerPoint Export:** python-pptx
- **Frontend:** React + Tailwind (optional web dashboard)
- **MCP Server:** Python (FastMCP)
- **Desktop Wrapper (Optional):** Tauri v2

### Data Schema

```sql
CREATE TABLE entities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT,
    currency VARCHAR(3) DEFAULT 'USD',
    parent_id TEXT
);

CREATE TABLE kpis (
    id TEXT PRIMARY KEY,
    entity_id TEXT,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    formula TEXT NOT NULL,
    category TEXT NOT NULL,
    unit TEXT,
    target REAL,
    threshold_green REAL,
    threshold_red REAL
);

CREATE TABLE kpi_values (
    id TEXT PRIMARY KEY,
    kpi_id TEXT,
    period TEXT NOT NULL,
    value REAL NOT NULL,
    source_hash TEXT,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE trends (
    id TEXT PRIMARY KEY,
    kpi_id TEXT,
    period TEXT NOT NULL,
    value REAL NOT NULL,
    moving_avg_3m REAL,
    moving_avg_6m REAL,
    moving_avg_12m REAL,
    anomaly_flag BOOLEAN DEFAULT false,
    anomaly_reason TEXT
);

CREATE TABLE variances (
    id TEXT PRIMARY KEY,
    kpi_id TEXT,
    period TEXT NOT NULL,
    actual REAL NOT NULL,
    budget REAL,
    prior_year REAL,
    forecast REAL,
    variance_budget REAL,
    variance_budget_pct REAL,
    variance_prior_year REAL,
    variance_prior_year_pct REAL,
    explanation TEXT
);

CREATE TABLE board_packs (
    id TEXT PRIMARY KEY,
    entity_id TEXT,
    period TEXT NOT NULL,
    title TEXT NOT NULL,
    sections JSON NOT NULL,
    file_path TEXT,
    file_hash TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE lineage (
    id TEXT PRIMARY KEY,
    kpi_id TEXT,
    period TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_field TEXT,
    source_system TEXT,
    source_timestamp TIMESTAMP
);
```

### Data Flow

```
[ Accounting System / Spreadsheet ]
       │
       │ 1. Import / Sync
       ▼
[ Data Ingestion Engine ]
       │
       │ 2. Parse, validate, store in Parquet
       ▼
[ KPI Engine ]
       │
       │ 3. Calculate all KPIs for period
       ▼
[ Trend Analyzer ]
       │
       │ 4. Time series, moving averages, anomaly detection
       ▼
[ Variance Engine ]
       │
       │ 5. Compare actual vs. budget/prior year/forecast
       ▼
[ DuckDB Storage ]
       │
       │ 6. Store KPIs, trends, variances
       ▼
[ MCP Server ]
       │
       │ 7. Expose as MCP tools for AI agents
       ▼
[ Board Pack Generator ]
       │
       │ 8. PDF/PPTX with charts and commentary
       ▼
[ Evidence Export ]
       │
       │ 9. JSON/ZIP with data source, calculations, hashes
```

## Security & Data Compliance

- **Local-First:** Financial data stays on your machine. No cloud upload.
- **Zero Telemetry:** No usage data collected or transmitted.
- **No Cloud Dependency:** Works fully offline.
- **Data Ownership:** Parquet files are the single source of truth.
- **AI Boundary:** AI drafts variance commentary. Code calculates KPIs. No AI-generated numbers.

## MCP Tools

- `reporting.ingest` — pull data from accounting system or spreadsheet
- `reporting.calculate_kpis` — calculate all KPIs for a period
- `reporting.trend` — generate trend analysis for a KPI
- `reporting.variance` — compare actual vs. budget/prior year/forecast
- `reporting.benchmark` — compare entities
- `reporting.board_pack` — generate board pack (PDF/PPTX)
- `reporting.lineage` — query data lineage for any KPI
- `reporting.export` — export evidence pack (JSON/ZIP)

## Skills

- `yoraito-reporting.md` — teaches AI agent the reporting workflow: ingest → calculate KPIs → trend → variance → board pack → export

## Development Roadmap

### Phase 1: Core
- [ ] Data model + DuckDB schema
- [ ] Data ingestion (QBO/Xero/CSV/Excel)
- [ ] KPI calculation engine (revenue, margin, cash, growth, AR/AP aging)
- [ ] Trend analysis (time series, moving averages)

### Phase 2: Analysis
- [ ] Variance analysis (actual vs. budget/prior year/forecast)
- [ ] Anomaly detection
- [ ] Benchmarking (entity comparison)
- [ ] Custom KPIs (user-defined formulas)

### Phase 3: Board Packs
- [ ] Board pack generation (PDF with charts)
- [ ] PowerPoint export
- [ ] Customizable templates (logo, colors, layout)
- [ ] AI-drafted variance commentary

### Phase 4: Polish & Launch
- [ ] Data lineage (drill-down from KPI to transaction)
- [ ] Evidence export (JSON/ZIP)
- [ ] MCP server + skills
- [ ] Web dashboard (React + Tailwind)
- [ ] README + documentation
- [ ] Demo video
- [ ] Blog post
- [ ] Publish to GitHub + npm

## Success Metrics
- 500 GitHub stars in first month
- 20 active users (CFOs using it for board packs)
- 5 blog posts / demo videos / community mentions

## What We're NOT Building
- No accounting (use QBO/Xero for that)
- No ERP (that's yoraito-erp's job)
- No real-time dashboards (batch reporting is fine for v1)
- No AI that calculates numbers (AI proposes, code executes)
- No custom chart builder (use standard chart types)
- No mobile app (responsive web first)
- No multi-user collaboration (single-user first, multi-tenant in v2)
- No machine learning forecasting (v2 feature)
- No ESG reporting (v2 feature)

## Yoraito Core

When started, pin `7f1ef75` and reuse `yoraito_core.period`, `currency`, `fx`, `mapping`, `excel` and `evidence`. Keep report layouts and KPI definitions here. See `yoraito-core/docs/ADOPTION.md` and `docs/GENERICITY.md`.
