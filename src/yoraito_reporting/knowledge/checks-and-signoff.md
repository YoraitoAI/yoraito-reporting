# Checks and sign-off

## What the Checks page does
The Checks page runs reliability checks on the active dataset: the trial balance balances, assets equal liabilities plus equity, profit ties out between statements, mapping and budget coverage, duplicate and negative lines, and unusual spikes. Each check is pass, warning or fail. Use "Run checks again" after you change data.

## What blocks sign-off
A critical failure keeps the sign-off gate closed, and the report cannot be approved until it is fixed. Warnings do not block approval but should be read. Common causes of a failed balance check: a ledger left unplaced (left out of the report), a month that does not balance, or a missing adjusting entry. Fix it on the Data page (place the ledger, or record an adjusting entry) and run the checks again.

## The balance sheet does not balance, what do I do
If the balance sheet or the Checks page says it does not balance (assets do not equal liabilities plus equity, or the trial balance debits and credits differ), look at these in order. First, find ledgers that were left out: any ledger you did not place on the Data page is excluded and creates the difference; place it and build again. Second, check the month's file is the right one (a year-to-date file needs the year-to-date setting). Third, if the difference is real and known, an accountant records an adjusting entry with a reason ("Adjust by" fills in the balancing amount). Then run the checks again.

## How do I submit a report for review
Open Review & sign-off. Click "Submit for review" (a comment is optional). A report starts as pending; submitting moves it to submitted. A pending or rejected report can be submitted.

## How do I approve a report
Approve is only possible on a submitted report. The reliability checks must have no critical failure (the gate must be open). If any check still shows a warning or non-critical failure, you must add a comment saying why you are approving anyway. Type the comment in the box above the buttons, then click Approve.

## Reject and reopen
Reject works on a submitted or approved report and needs a comment saying what is wrong. Reopen works on a submitted, approved or rejected report and needs a comment saying why. A rejected report can be corrected and submitted again.

## Rules for approval
Approval needs a prior submission and is blocked while a critical check fails. The server loads the saved dataset itself, so the checks cannot be bypassed by sending different figures. An approval records a fingerprint of the data: if the saved figures change afterwards, the report shows as pending again, so an out-of-date approval is never read as current.

## Audit trail and comments
Every action (submit, approve, reject, reopen, comment) is written to a tamper-evident audit trail with who did it and when. Comments can be added on the review page and on individual P&L lines.

## Who approves
This is a single-user app, so the same person can prepare and approve. The sign-off screen says "same person prepared and approved" rather than pretending there was a second approver. For a real four-eyes control, export the report and have a colleague review it outside the app.
