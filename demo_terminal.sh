#!/bin/bash
cd /Users/vikash/dev/yoraito-reporting
clear
echo "=== yoraito-reporting CLI demo ==="
sleep 3
echo ""
echo ">>> Health check"
curl -s http://127.0.0.1:17922/api/health
echo ""
sleep 4
echo ""
echo ">>> KPI definition: revenue"
.venv/bin/python -m yoraito_reporting.cli kpi revenue
sleep 4
echo ""
echo ">>> Query trial balance"
.venv/bin/python -m yoraito_reporting.cli query "SELECT account_name, debit, credit FROM trial_balance"
sleep 5
echo ""
echo ">>> Verify event log integrity"
.venv/bin/python -m yoraito_reporting.cli verify
sleep 3
echo ""
echo ">>> Generate MIS workbook"
.venv/bin/python -m yoraito_reporting.cli report mis --title "Q1 2026 MIS" --output /tmp/scratchpad/mis.xlsx
sleep 3
echo ""
echo ">>> Generate board pack PDF"
.venv/bin/python -m yoraito_reporting.cli report board_pack --title "Q1 2026 Board Pack" --output /tmp/scratchpad/board_pack.pdf
sleep 3
echo ""
echo ">>> Generate executive summary"
.venv/bin/python -m yoraito_reporting.cli report executive_summary --input demo_data/values.json 2>/dev/null || .venv/bin/python -c "from yoraito_reporting.executive_summary import generate; print(generate({'revenue':50000,'net_income':25000,'cogs':15000,'operating_expenses':10000}))"
sleep 4
echo ""
echo ">>> Demo complete"
sleep 5