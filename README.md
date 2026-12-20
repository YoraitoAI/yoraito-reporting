<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="src/yoraito_reporting/web/static/insights/brand/reporting-lockup-paper-transparent.svg">
    <img alt="Yoraito Reporting" src="src/yoraito_reporting/web/static/insights/brand/reporting-lockup-ink-transparent.svg" width="360">
  </picture>
</p>

# yoraito-reporting

Open-source financial reporting and analytics, an alternative to Fathom, Syft and Spotlight Reporting. KPI dashboards, trend analysis, variance, MIS workbooks, board packs and data lineage. Local-first: financial data stays on your machine. No per-entity fees.

**Status: alpha.** The `/insights` app and the CLI work from a trial balance. Check every output against your accounting system before relying on it. The legacy React dashboard at `/` is older than `/insights`; new work should use `/insights`.

## Features

- **KPI engine** — 19 default financial KPIs (revenue, margin, cash, growth, DSO, DPO, ratios) with formula evaluation and custom KPIs.
- **Variance analysis** — actual vs budget, prior period, year-over-year, forecast.
- **Parquet snapshots + DuckDB** — queryable data lake, idempotent sync.
- **MIS workbook builder** — multi-sheet Excel (Income, Expenses, Balance Sheet, Cash Flow, Ratios) with config-driven head mapping.
- **Board packs** — simple PDF and PowerPoint files built from text you supply, through the legacy API at `/`, the MCP server and the `report board_pack` CLI. They are not connected to the `/insights` app yet: there, use the Reports page (print to PDF) and the MIS workbook.
- **Data lineage** — drill-down from KPI to source transaction, persisted to Parquet.
- **AI integration** — AI proposes (commentary, SQL, anomaly narrative); code executes. No AI-generated numbers. Configure a provider in **AI settings** in the app; AI is off by default.
- **MCP server** — exposes reporting tools to AI agents.
- **Web app** — the local `/insights` app (budget vs actual, balance sheet and cash flow from trial balances, MIS pack, review trail; no sign-in, it only listens on this computer), plus a legacy React dashboard at `/`.
- **CLI** — serve, verify, ingest, query, kpi, report.

## Quick start

```bash
# install; yoraito-core is fetched from its public commit
uv sync --extra dev

# run daemon
uv run yoraito-reporting serve
# open http://127.0.0.1:17922
```

## Budget analysis, checks and sign-off

A full app at **http://127.0.0.1:17922/insights** (after `yoraito-reporting serve`): land on an Overview, and move between
views from a sidebar. All figures are computed by code (`Decimal`), never by an AI.

**No login.** This is a single-user app: your data stays on your computer, so there are no accounts, passwords or roles. The server listens on
`127.0.0.1` only (keep it that way, since nothing asks for a password), and requests that another website's page tries to make are refused.
The review log records actions under the name you sign in to this computer with; set `YORAITO_USER='Asha'` to use a different name. Because one person prepares and approves, the
sign-off screen says so honestly ("same person prepared and approved") instead of requiring a second approver.

**AI assistant.** An **AI assistant** switch sits at the bottom of the sidebar, off by default. Users just switch it on and a small round chat icon
appears at the bottom right. It answers questions about the app (how to upload a trial balance, what a page shows, how sign-off works), summarizes the report on screen,
explains variances and checks, and answers general finance questions.

On the desktop, click **AI settings** under the switch and choose a model: Ollama (on this computer, no key), OpenAI or any OpenAI-compatible service such as
OpenRouter (base URL `https://openrouter.ai/api/v1`), or Anthropic. The key is saved only on this computer (`ai-settings.json` in the data folder) and never sent back
to the browser. A hosted install can instead give the **server** an OpenRouter key, which then wins over AI settings: copy `.env.example` to `.env` (git-ignored), put
your key in it and start the server:

```
OPENROUTER_API_KEY=sk-or-...            # required for the assistant
OPENROUTER_MODEL=your-model-id          # required: any OpenRouter model name
```

A real environment variable wins over the `.env` file; with Docker, `docker compose` passes both through. Without either, the switch says "Not set up" and opens AI settings.
The assistant never does the maths: the server rebuilds the figures from the saved report, sends the model a text summary of them, and tells it to quote only those numbers.
What it says about the app itself (steps, button names, rules) comes from the app's own guide in `src/yoraito_reporting/knowledge/`: the sections that best match the question are retrieved and sent with it. Any figure in an answer that is not in the report is flagged under the answer. While it is on, a user's question, that summary and the retrieved guide sections go to the chosen model (or OpenRouter, with a server key); switching it off stops that. How it works step by step, how it is evaluated (`python scripts/eval_assistant.py`) and how to extend it: [docs/AI_ASSISTANT.md](docs/AI_ASSISTANT.md).

**What is in it**

- **Overview**: KPIs, net profit by month (actual vs budget), what moved profit, a "needs attention" list, and a plain-language summary.
- **P&L: budget vs actual**: favourable or adverse *for profit*, a tolerance (default 5%), unbudgeted lines flagged; search, filter and sort; click a line to
  **drill down** (month by month, comments on that line). Choose a month, quarter or the whole year from the top bar, and the units (thousands, lakhs, millions, crores).
- **Balance sheet** and **Cash flow** (from trial balances): the balance sheet with last month beside it and a does-it-balance banner; an indirect cash flow statement (operating, investing, financing) that says honestly how much of the change in cash it cannot explain. Both export to CSV, as does the P&L.
- **Scorecard** (the page a CEO opens first): about twenty business-health measures (growth, margins, EBITDA, cash and cash cover, current and quick ratio, days to collect and pay, leverage) with this month against last, a sparkline per measure, a profit bridge, margin / cash / working-capital charts, and a table that shows how each one is worked out. It reuses the repository's existing KPI registry (`kpi.py`); `health.py` only turns the trial-balance statements into that registry's inputs. Colours use stated rules of thumb; a measure a trial balance cannot support is shown as a dash, never as zero.
- **Tally multi-month trial balance, adjustments and the MIS pack**: an Excel export with several months side by side (split header, nested group rows with their own totals, junk characters) is read in one go; each ledger is placed from its group path; each month shows whether it balances, and an accountant can record an **adjusting entry** (month, ledger, side, amount, mandatory reason) that is kept with the report. **Reports → MIS pack (.xlsx)** downloads Summary P&L, Summary BS with a CHECK row, cash flow, metrics, budget variance and the adjustments, month by month, with live formulas. What a trial balance cannot supply (tax computation, depreciation register, provision and prepaid schedules, commentary) is listed in `docs/ACCOUNTANT_MIS_PARITY.md`.
- **Analysis** (drivers by group, % of revenue, month on month, run-rate) and **Revenue FX** (variance split into volume and exchange rate).
- **Checks**: trial balance balances, assets = liabilities + equity, profit ties out, mapping and budget coverage, duplicate and negative lines, spikes. A critical failure blocks sign-off.
- **Reports**: a chart-based report: income, expenses and profit by month; a **profit bridge** (budget profit to actual profit through the biggest drivers); donuts for where the money goes and comes from; budget vs actual by group; costs as a share of revenue; the volume-vs-exchange-rate split; and **your own charts** (pick lines and a type: bars, stacked, line, area, donut). Plus the commentary, a management workbook (`.xlsx`, variances and totals are live formulas) and print/PDF.
- **Review & sign-off**: submit, approve, reject or reopen; comments; a tamper-evident audit trail. The server loads the saved dataset itself, so the checks cannot be bypassed by sending different figures. Approval needs a prior submission, is blocked by a critical check, and is dropped if the saved figures for that period change.
- **Data**: **upload a trial balance and the MIS is built** (see below); saved datasets (a sample is loaded the first time); import a budget from Excel month by month (it proposes matches; you confirm); or upload a P&L CSV / paste JSON.

**From trial balance to MIS.** On **Data -> Trial balance -> MIS**: upload a CSV or Excel trial balance (or click *Try the sample trial balance*).
The layout is read from the header text, never guessed from the numbers, and shown back to you (which column is Debit, which row is the header, which rows were skipped).
Each ledger is then *proposed* a place (income, expense, asset, liability, equity) from, in order: a choice you made before, the file's own Type column, keywords in the name
("salaries" -> Employee cost), the file's group text, and the account-code convention. Ledgers that need a decision are listed first; you confirm or change them, and your
choices are remembered for next month. Building creates the P&L and balance sheet in `Decimal` and runs the checks. One file is one month: the month's movement on income and
expense accounts and the closing balance on the others. Add each month to the same report for trends, then import the budget month by month. If your system only exports **year-to-date** figures, say so after uploading (it also suggests this when the numbers look cumulative) and pick the month your financial year starts in: each month is then worked out as this file less the earlier months of the same year. Group subtotal rows that would double-count are removed only when that is what makes the file balance, and you can switch that off. An unplaced ledger is left out and
shows up as a balance-sheet imbalance, which closes the sign-off gate, so a missing ledger cannot go unnoticed.

```
GET  /api/auth/me                  GET/PUT /api/insights/ai/settings (on/off only)        POST /api/insights/ai/chat
GET  /api/insights/workspace         POST /api/insights/analyze         POST /api/insights/report/mis
GET/POST/PUT/DELETE /api/insights/datasets[/{id}[/activate]]          POST /api/insights/budget/upload | apply | apply-monthly
GET  /api/insights/tb/sample        POST /api/insights/tb/parse | build
GET/POST /api/insights/review/{id}[/status|/comment|/submit|/approve|/reject|/reopen]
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
uv run pytest -q            # 600+ unit/integration tests
cd e2e && npx playwright test  # Playwright smoke tests
```

## Architecture

Python (FastAPI) daemon, the local `/insights` web app, a legacy React dashboard, DuckDB over Parquet (via yoraito-core), Decimal money, hash-chained event log, MCP server. See `docs/user_guide.md` for the user guide.

## MCP server in the desktop install

The Windows installer also ships `yoraito-reporting-mcp.exe` at
`%LOCALAPPDATA%\Programs\Yoraito Reporting\resources\mcp\yoraito-reporting-mcp.exe`. The release page carries the same
binary and its SHA-256. Add it as a local stdio MCP server.

It reads and writes the same `~/.yoraito/reporting` data as the app. The Claude suite serves the
same tools through `yoraito-mcp`; this standalone binary is for YoraitoWork, Cursor and other
MCP clients.

## License

AGPL-3.0-only. See LICENSE.

## Brand

The logo files and colors come from the Yoraito Labs lockups (v2). In this repository:

- `src/yoraito_reporting/web/static/insights/brand/`: the reporting lockup (for light and dark backgrounds), the mark, and the app icon / favicon. The `/insights` app serves them at `/insights/brand/<name>.svg`.
- `desktop/assets/icon.ico` and `icon.png`: the desktop app icon, generated by `python desktop/make_icon.py` (needs Pillow). `desktop/loading.html` carries the "yoraito desktop" lockup inline.
- Colors: ink `#10192E`, paper `#FAF8F3`, gold `#D9A441`. Gold is brand chrome only (logo, sidebar, chat icon). It is close to the warning amber, so it is never used for status colors or in charts. Headings use a serif stack (`Fraunces`, then `Iowan Old Style`, Palatino, Georgia); no font file is bundled, so the app stays offline-friendly.
