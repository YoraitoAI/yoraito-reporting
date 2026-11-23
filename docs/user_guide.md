# User Guide

## Ingest data

Prepare a JSON file with rows and run:

```bash
yoraito-reporting ingest data.json --dataset trial_balance
```

## Query

```bash
yoraito-reporting query "SELECT account_name, debit, credit FROM trial_balance"
```

## KPIs

```bash
yoraito-reporting kpi revenue
```

## Reports

Generate MIS workbook, executive summary, report pack, or board pack via the `report` command.

## Web UI

Start the daemon and open http://127.0.0.1:17922. Click a KPI row for drill-down.