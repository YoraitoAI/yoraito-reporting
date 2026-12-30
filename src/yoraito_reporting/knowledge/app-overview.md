# Yoraito Reporting: overview

## What is Yoraito Reporting, and what is it for
Yoraito Reporting turns a trial balance and a budget into a P&L (budget vs actual), a balance sheet, a cash flow statement, a business scorecard, reliability checks, an Excel MIS pack and a review and sign-off step. It runs on your own computer: the data stays on your machine. Open the Yoraito Reporting desktop app, or, if you started it from the command line, the address it printed.

## Pages in the sidebar
The sidebar has these pages: Overview, Scorecard, P&L: budget vs actual, Analysis, Balance sheet, Cash flow, Surplus, Revenue FX, Checks, Reports, Review & sign-off, Data. Use Data to add or change what the report is built from. Everything else is read from the active dataset.

## Single user, no login
There are no accounts, passwords or roles. It is a single-user app and the server only listens on this computer (127.0.0.1). The review log records actions under the name you sign in to this computer with, or under the name in the YORAITO_USER setting. Because one person prepares and approves, the sign-off screen says so honestly ("same person prepared and approved").

## Period and units
At the top of each report page you choose the period (one month, a quarter, or the whole year) and the units (units, thousands, lakhs, millions or crores). Units only change how amounts are shown. The Data page does not use the period or units.

## Sample data
The first time you open the app it shows a built-in sample company so you can look around. A banner says when the active dataset is the sample. Add your own data on the Data page; "Load sample" adds the sample again as a new dataset if you want to try things out.

## All figures come from code
Every figure in the app is calculated by code (exact Decimal arithmetic), never by an AI. Favourable and adverse are always judged for profit: more income than budget is favourable, more expense than budget is adverse.
