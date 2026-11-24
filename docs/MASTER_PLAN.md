# yoraito-reporting — Master Build Plan (Full Fathom Parity)

## Honest assessment

The vertical slices 0-14 produced a working scaffold (~25% of Fathom's features).
The remaining ~75% must be built. This plan maps every Fathom feature to either
"already in yoraito-core" (reuse, don't rebuild) or "needs new code".

## Core capabilities to reuse (DO NOT reinvent)

| Fathom feature | Core module | Status |
|---|---|---|
| Trial balance, P&L, BS, aging | core.connectors.*.reports | Available, not wired |
| Multi-entity consolidation | core.consolidation.consolidate | Available, not wired |
| FX conversion (95+ currencies) | core.consolidation.fx | Available, not wired |
| Standard chart of accounts | core.consolidation.chart (DEFAULT_CHART) | Available, not wired |
| Account mapping | core.consolidation.mapping, core.mapping | Available, not wired |
| Auto-suggest mappings | core.consolidation.suggest | Available, not wired |
| Group management | core.consolidation.group | Available, not wired |
| Money (Decimal, banker's rounding) | core.money | ✅ Used |
| Storage (Parquet + DuckDB) | core.storage.SnapshotStore | ✅ Used |
| LLM (provider-agnostic) | core.llm | ✅ Used (Slice 11) |
| MCP scaffold | core.mcp (server, audit, boundary, daemon) | ⚠️ Using MCPServer directly |
| Evidence packs (hash-chained ZIP) | core.evidence.EvidencePack | ✅ Used (evidence_export) |
| Excel writing (formatted) | core.excel.WorkbookBuilder | ✅ Used (Slice 8) |
| Currency (normalize, scale) | core.currency | ✅ Used (Slice 4) |
| Periods (parse, fiscal calendar) | core.period | ⬜ Not adopted |
| Trace IDs | core.trace | ⬜ Not adopted |
| Audit logging | core.mcp.audit | ⬜ Not adopted |
| Close package | core.close_package | ⬜ Not adopted |
| Matching (fuzzy) | core.matching | ⬜ Not adopted |
| Redaction | core.redact | ⬜ Not adopted |
| SQL guard | core.sqlguard | ⬜ Not adopted |
| Skills/agent | core.skills, core.agent | ⬜ Not adopted |

## Build phases (by value, not by slice number)

### Phase 1: Core analytics (highest value, ~1 week)
These make the tool actually useful for a CFO.

1. **KPI library (50+ KPIs)** — expand kpi.py with all Fathom default KPIs
   - Reuse: core.money, core.period
   - New: kpi_definitions for all 50+ KPIs with formulas

2. **Trend Analysis** — ✅ Done (trend.py)
   - Reuse: core.period for period parsing

3. **Variance Analysis** — ✅ Done (variance.py + variance_engine.py)

4. **Cash Flow Analysis** — NEW
   - Reuse: core.connectors (cash flow statement), core.money
   - New: cash_flow_analysis.py (inflows/outflows, waterfall, runway)

5. **Profitability Analysis** — NEW
   - Reuse: core.connectors (P&L), core.money
   - New: profitability.py (margins, breakeven, margin of safety)

### Phase 2: Consolidation & multi-entity (high value for PE, ~1 week)
6. **Consolidation wiring** — wire core.consolidation into reporting
   - Reuse: core.consolidation.* (all of it)
   - New: consolidation_service.py (thin wrapper, MCP tools, web UI)

7. **Multi-entity comparison** — ✅ Done (comparison.py)
   - Enhance: percentile ranking, benchmarking

8. **Group benchmarking** — NEW
   - Reuse: core.consolidation.group
   - New: benchmarking.py (percentile ranking, segmentation)

### Phase 3: Reporting & board packs (~1 week)
9. **Financial statements** — ✅ Done (statements.py)
   - Enhance: detailed mode, custom formatting

10. **Report builder** — NEW (drag-and-drop web UI)
    - Reuse: @yoraito/ui (DataGrid, Charts), core.excel
    - New: web report editor component

11. **Board pack templates** — NEW
    - Reuse: reportlab, python-pptx, core.evidence
    - New: template system (cover page, brand, layout)

12. **Auto-text placeholders** — NEW
    - New: placeholder engine (latest numbers in text)

13. **Report templates (ready-made)** — NEW
    - New: template library (5-10 standard templates)

### Phase 4: Forecasting (~1 week)
14. **Three-way forecasting** — NEW
    - Reuse: core.money, core.period
    - New: forecast_engine.py (P&L, BS, CF forecast, drivers, scenarios)

15. **Scenario planning** — NEW
    - New: scenario.py (best/worst/base cases)

### Phase 5: AI & commentary (~3 days)
16. **AI commentary writer** — enhance (already basic)
    - Reuse: core.llm, core.aiboundary, core.prompts
    - Enhance: full commentary writer with auto-text

17. **NL→SQL** — ✅ Done (run_nl_query)

18. **Anomaly detection** — ✅ Done (detect_anomalies)

### Phase 6: Polish & launch (~3 days)
19. **Web UI full** — enhance dashboard to full app
20. **MCP server full** — 10+ tools, boundary enforcement, audit
21. **Data lineage drill-down** — enhance (KPI→account→transaction→source)
22. **Evidence export** — ✅ Done (evidence_export.py)
23. **README + docs + demo**

## What NOT to build (use existing)
- Trial balance, P&L, BS, aging → core connectors
- Multi-entity consolidation → core consolidation
- FX conversion → core consolidation.fx
- Money → core.money
- Storage → core.storage
- LLM → core.llm
- MCP scaffold → core.mcp
- Evidence packs → core.evidence
- Excel → core.excel
- Currency → core.currency
- Periods → core.period
- Trace IDs → core.trace
- Audit → core.mcp.audit
- Matching → core.matching
- Redaction → core.redact
- SQL guard → core.sqlguard

## Build priority (by user value)
1. KPI library (50+) — makes it actually useful
2. Cash Flow Analysis — core reporting need
3. Profitability Analysis — core reporting need
4. Consolidation wiring — PE portfolio use case
5. Report builder + templates — reporting use case
6. Three-way forecasting — planning use case
7. AI commentary (full) — differentiator
8. Everything else

## Immediate next steps
1. Expand KPI library to 50+
2. Build Cash Flow Analysis
3. Build Profitability Analysis
4. Wire consolidation
5. Build report builder
EOF