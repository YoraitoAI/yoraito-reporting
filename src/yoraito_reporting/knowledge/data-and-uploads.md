# Data page: getting your numbers in

## The Data page tabs
The Data page has a "Saved datasets" table and an "Add data" card with five tabs: Trial balance → MIS, Import budget (Excel), Upload P&L CSV, Paste JSON, and Load sample. Pick the tab for what you have.

## How do I upload a trial balance
Go to Data, open the "Trial balance → MIS" tab, choose a CSV or Excel trial balance file (or click "Try the sample trial balance"). The app reads the layout from the header text and shows it back to you: which column is Debit, which row is the header, which rows were skipped. It then proposes a place for each ledger (income, expense, asset, liability, equity). Ledgers that need a decision are listed first: confirm or change them, then build the report. Your choices are remembered for next month.

## How ledgers are placed
Each ledger is proposed a place using, in order: a choice you made before, the file's own Type column, keywords in the name (for example "salaries" becomes Employee cost), the file's group text, and the account-code convention. A ledger left unplaced is left out and shows up as a balance sheet imbalance in the Checks page, which closes the sign-off gate, so a missing ledger cannot go unnoticed.

## One file is one month
One trial balance file is one month: the month's movement on income and expense accounts and the closing balance on the other accounts. Add each month to the same report to get trends. Then import the budget month by month.

## Year-to-date (YTD) trial balances
If your accounting system only exports year-to-date (YTD) or cumulative figures, say so after uploading (the app also suggests it when the numbers look cumulative) and pick the month your financial year starts. Each month is then worked out as this file less the earlier months of the same year.

## Tally multi-month trial balance
An Excel export from Tally with several months side by side (split header, nested group rows, junk characters) is read in one go. Each ledger is placed from its group path and each month shows whether it balances. Group subtotal rows that would double-count are removed only when that is what makes the file balance, and you can switch that off. Reading stops at a balanced Grand Total: rows below it (an accountant's workings that repeat ledgers above) are left out and named in a warning. Income tax, deferred tax and depreciation get lines of their own even when the books keep them inside another group.

## Show full income
Sometimes income is booked after a group company has deducted costs from it, so the trial balance holds only the net amount. If the same workbook has a report sheet that lists those costs (lines with the code "NA") and they explain the difference in every month, the app offers "Show full income" and ticks it. The report then shows the full income and lists the costs as expenses. Profit does not change. Each amount is kept as an adjusting entry, so it can be traced. If the figures do not agree in every month, nothing is offered. Untick it to report income as the trial balance has it.

## Adjusting entries
If a month does not balance, an accountant can record an adjusting entry: month, ledger, side (debit or credit), amount and a mandatory reason. The button "Adjust by" next to an unbalanced month fills the form with the amount that would balance it. Adjustments are kept with the report and appear in the MIS pack.

## How do I import a budget
A budget workbook on its own works, and so does the accountant's MIS workbook when it has budget columns: you need only one of them. Months in the budget that are not in the report yet are ignored, so import it again after you add a month. A file protected with a password cannot be read: save a copy without the password.

Go to Data, open "Import budget (Excel)", and choose your finance team's budget workbook (.xlsx). The app finds the month columns and line names and proposes which of your lines each budget row belongs to, with a confidence. You check the matches (change or skip any), then click "Apply the matched budget". Nothing is saved until you apply. For a report built from trial balances the budget is loaded month by month. If no month in the file matches a month in the report, check the headings (like Aug-26). The accountant's MIS workbook works too: the sheet that has a Budget and an Actual column for each month is used, and only its budget columns are read. Rows are matched by account code first, so build the trial balance before you import the budget. Rows without a match are listed first; leave them unmatched and they are not in the budget.

## Upload a P&L CSV
On the "Upload P&L CSV" tab, use one row per line with the columns: line, section (income or expense), group (optional), actual, budget (optional). "Download a template" gives you a starter file. Rows that cannot be used are listed as skipped. Give the dataset a name and save it.

## Paste JSON
The "Paste JSON" tab is for advanced use: the full report object, including per-month figures, trial balance, balance sheet and fx_lines. It is validated before saving.

## Saved datasets
Every upload is saved as a dataset. The active dataset is what every page shows. Use "Use this" to switch the active dataset and "Delete" to remove a non-active one (this cannot be undone).
