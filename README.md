# yoraito-reporting

Open-source financial reporting and analytics — an alternative to Fathom, Syft, and Spotlight Reporting. KPI dashboards, trend analysis, variance, MIS workbooks, board packs, and data lineage. Local-first: financial data stays on your machine. No per-entity fees.

## Features

- **KPI engine** — 19 default financial KPIs (revenue, margin, cash, growth, DSO, DPO, ratios) with formula evaluation and custom KPIs.
- **Variance analysis** — actual vs budget, prior period, year-over-year, forecast.
- **Parquet snapshots + DuckDB** — queryable data lake, idempotent sync.
- **MIS workbook builder** — multi-sheet Excel (Income, Expenses, Balance Sheet, Cash Flow, Ratios) with config-driven head mapping.
- **Board packs** — PDF and PowerPoint with embedded charts and AI commentary.
- **Data lineage** — drill-down from KPI to source transaction, persisted to Parquet.
- **AI integration** — AI proposes (commentary, SQL, anomaly narrative); code executes. No AI-generated numbers.
- **MCP server** — exposes reporting tools to AI agents.
- **Web UI** — React + @yoraito/ui dashboard with drill-down.
- **CLI** — serve, verify, ingest, query, kpi, report.

## Quick start

```bash
# install (yoraito-core must be a sibling checkout)
uv sync --extra dev

# run daemon
uv run yoraito-reporting serve
# open http://127.0.0.1:17922
```

## CLI

```bash
yoraito-reporting serve [--host 127.0.0.1] [--port 17922]
yoraito-reporting verify
yoraito-reporting ingest <file.json> --dataset report_cells --tenant default
yoraito-reporting query "SELECT COUNT(*) FROM trial_balance" --tenant default
yoraito-reporting kpi revenue
yoraito-reporting report mis --title MIS --output mis.xlsx
yoraito-reporting report executive_summary --input values.json
yoraito-reporting report report_pack --title P --input pack.json --output pack.json
yoraito-reporting report board_pack --title BP --output bp.pdf
```

## Docker

```bash
docker-compose up --build
```

## Tests

```bash
uv run pytest -q            # 125+ unit/integration tests
cd e2e && npx playwright test  # Playwright smoke tests
```

## Architecture

Python (FastAPI) daemon + React/@yoraito/ui web dashboard, DuckDB over Parquet (via yoraito-core), Decimal money, hash-chained event log, MCP server. See `docs/prds/` for the full PRD and vertical-slice plan.

## License

MIT. See LICENSE.