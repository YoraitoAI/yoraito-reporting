# Demo Video Script

1. Start daemon: `yoraito-reporting serve`
2. Open http://127.0.0.1:17922 — show KPI dashboard with charts.
3. Click a KPI row — show drill-down lineage panel.
4. Run CLI: `yoraito-reporting kpi revenue`, `yoraito-reporting query "SELECT ..."`.
5. Generate MIS: `yoraito-reporting report mis --output mis.xlsx` — open in Excel.
6. Generate board pack: `yoraito-reporting report board_pack --output bp.pdf` — open PDF with embedded charts.
7. Show `yoraito-reporting verify` (event log integrity).
8. Highlight: local-first, no per-entity fees, full data lineage.