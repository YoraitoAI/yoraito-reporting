# Reading the pages

## Overview page
The Overview shows headline KPIs, net profit by month (actual against budget), what moved profit most, a "needs attention" list and a plain-language summary written by the app's own rules.

## P&L: budget vs actual
This page compares each line's actual with its budget. Each line is judged for profit: favourable (helps profit), adverse (hurts profit) or on track when it is within the tolerance. The default tolerance is 5%. Lines with no budget are flagged as unbudgeted. You can search, filter and sort, and click a line to drill down: its month-by-month figures and the comments on that line. The profit effect column is positive when the line helps profit. The totals ignore the filters. The P&L can be exported to CSV.

## Favourable and adverse
Favourable means better for profit than budget, adverse means worse. For income, actual above budget is favourable. For expenses, actual above budget is adverse. A variance is actual minus budget; its percentage is relative to budget.

## Scorecard
The Scorecard is the page a CEO opens first: about twenty business-health measures (growth, margins, EBITDA, cash and cash cover, current and quick ratio, days to collect (DSO) and days to pay (DPO), leverage) showing this month against last month, a sparkline per measure, a profit bridge, charts for margin, cash and working capital, and a table showing how each measure is worked out. A measure a trial balance cannot support is shown as a dash, never as zero. Cash and working-capital measures need a trial balance for that month.

## Analysis page
Analysis shows what drives the variance by group, each line as a percentage of revenue, month-on-month change, and the run-rate: the monthly average so far and what it adds up to over a year at that pace.

## Balance sheet
The Balance sheet comes from trial balances. It shows the month with last month beside it and a banner saying whether it balances (assets = liabilities + equity). It can be exported to CSV. If there is no trial balance, the page says it needs one.

## Cash flow
The Cash flow page is an indirect cash flow statement from two consecutive trial balances: opening cash, operating, investing and financing, and closing cash. It says honestly how much of the change in cash it cannot explain (shown as Unexplained). It can be exported to CSV.

## Surplus
Surplus is how much of the year's profit can be paid out. It starts from profit after tax for the financial year up to the month shown, takes off cash that was paid but is not a cost in the P&L (deposits, purchases of assets, GST input credit), adds cash received that is not income (refunds), and adds back costs that used no cash (depreciation, deferred tax). Profit, depreciation and deferred tax come from the report. The other figures are not in a monthly trial balance, so the app reads them from the "Surplus" sheet of the accountant's MIS workbook, either when you build from that workbook or with "Read from Excel" on the Surplus page, or you type them with "Edit figures". If the workbook has no "Surplus" sheet, the app works these figures out from its "Summary BS" sheet: last March's closing balance less the latest month's, for deposits, fixed assets and GST credit, plus the gratuity provision less its fund. That result is provisional: confirm commitments, assets sold and profit already paid to partners. When they come from the "Surplus" sheet, the page shows whether the app's surplus agrees with the accountant's. Until the cash items are entered the page says it is not the surplus yet. The financial year starts in April unless you change it there.

## Revenue FX
Revenue FX splits the revenue variance of foreign-currency lines into a volume effect (selling more or less in the foreign currency) and an exchange-rate effect (the rate moved against the budget rate). The two add up to the total variance of the line.

## Charts you can add
On Reports you can add your own charts: pick lines and a chart type (bars, stacked, line, area or donut). Each chart has a remove button.
