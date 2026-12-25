---
name: budget-tracking
description: Builds budget spreadsheets and runs budget-versus-actual variance analysis - department and GL-mapped budget layouts in Excel or Google Sheets, monthly actuals import from accounting exports, favourable/unfavourable variance with materiality thresholds, YTD and full-year reforecast, accrual and timing explanations, and a variance commentary for owners and leadership. Use when asked to set up a budget tracker, compare actuals to budget, explain a variance, reforecast the year, or prepare a monthly budget review pack.
license: MIT
---

# Budget tracking

Budget tracking is working when actuals land in the tracker within days of month-end,
every material variance has an owner and a one-line explanation that says whether it is
timing or permanent, and the full-year forecast changes when reality does. A tracker
that nobody explains is just a second ledger.

Budgets feed tax, audit and board processes; flag for the accountant or finance lead
anything that touches accounting treatment (accruals, capitalisation, revenue
recognition) instead of deciding it.

## Workflow

1. Read the approved budget (often from the financial model; see financial-modeling)
   and the chart of accounts. Confirm the fiscal year and currency.
2. Map every GL account to exactly one budget line. Keep the map as its own tab.
3. Import actuals for closed months from the accounting system export (QuickBooks,
   Xero, NetSuite, Sage; P&L by month as CSV).
4. Compute monthly and YTD variance, flag material ones.
5. Get explanations from budget owners; classify timing vs permanent.
6. Update the full-year forecast (actuals for closed months + reforecast for the rest).
7. Publish the review pack.

## Tracker layout

| Tab | Content |
|---|---|
| `Budget` | Approved budget, one row per line, months in columns; locked after approval |
| `GL_Map` | GL account number, account name, budget line, owner |
| `Actuals_Raw` | Pasted accounting export, unedited, with export date |
| `Actuals` | SUMIFS of raw actuals by budget line and month via the map |
| `Variance` | Month, YTD and full-year variance with flags |
| `Forecast` | Closed months = actuals, open months = latest forecast |
| `Notes` | Variance explanations: line, month, amount, cause, timing or permanent, owner |

Core formulas (Excel and Google Sheets; months in row 1, budget lines in column A):

```text
Actuals!C5     =SUMIFS(Actuals_Raw!$E:$E, Actuals_Raw!$F:$F, $A5, Actuals_Raw!$B:$B, C$1)
               (raw export with a helper column F = budget line via XLOOKUP on GL_Map)
Helper F2      =XLOOKUP(A2, GL_Map!$A:$A, GL_Map!$C:$C, "UNMAPPED")
Variance (exp) =Budget!C5 - Actuals!C5      positive = under budget = favourable
Variance (rev) =Actuals!C5 - Budget!C5      positive = above budget = favourable
Variance %     =IF(Budget!C5=0, "n/a", Var / ABS(Budget!C5))
YTD actual     =SUMPRODUCT((Actuals!$C$1:$N$1<=$B$2) * Actuals!$C5:$N5)
               (row 1 = month-start dates for one fiscal year; B2 = report month date)
Unmapped check =COUNTIF(Actuals_Raw!F:F, "UNMAPPED") = 0
```

Use one sign convention throughout and say it at the top of every report: "positive =
favourable".

## Materiality

Flag a variance only when it is both large in percent and large in money, so tiny lines
do not generate noise and big lines do not hide:

| Budget size | Typical threshold (adjust to the company) |
|---|---|
| Small company, total budget under $2M | 10% and $2,500 |
| Mid-size department budgets | 10% and $10,000 |
| Board-level summary | 5% of total or a fixed amount set by finance |

Check YTD as well as the month: a series of small monthly overruns becomes material YTD.

The bundled script produces the month and YTD variance table with flags from a simple
CSV (`line,type,month,budget,actual`; blank actual = month not closed) and exits 2 when
anything is flagged:

```bash
python3 scripts/variance_report.py budget_vs_actual.csv --month 2026-09 --pct 10 --abs 5000
```

## Explaining variances

Every flagged line gets a note with four parts: what, why, timing or permanent, and the
forecast impact.

| Cause type | Example | Forecast treatment |
|---|---|---|
| Timing | Annual conference invoice paid in September, budgeted in October | No full-year change |
| Accrual missing | Contractor invoice not received by close | Ask finance to accrue; no full-year change |
| Volume | More hires, more seats, higher usage | Change forecast for remaining months |
| Price | Vendor price increase, FX movement | Change forecast; consider renegotiation |
| One-off | Legal settlement, emergency repair | Forecast unchanged after this month; note separately |
| Misclassification | Cost booked to the wrong GL account | Reclass with finance; fix the map if needed |
| Budget error | Line budgeted with wrong assumption | Note in forecast; do not edit approved budget |

Write explanations with numbers: "Paid search +$7.5k over: CPC rose 22% in September
after a competitor entered; plan to cut branded spend by $4k/month for Q4 (owner: Ana)."
"Higher than expected" is not an explanation.

## Reforecast

- Never overwrite the approved budget. Forecast lives in its own tab or column set.
- Full-year forecast = actuals to date + forecast for remaining months. Compare it to the
  full-year budget; this is the number leadership cares about.
- Reforecast monthly or quarterly; record the date and main changes for each version.
- When permanent variances accumulate, propose actions (cut, shift, request more budget)
  rather than only reporting.

## Review pack template

```markdown
# Budget review - <month> (fiscal year <FY>), actuals closed <date>
Sign convention: positive variance = favourable.

| | Month budget | Month actual | Var | YTD budget | YTD actual | YTD var | FY budget | FY forecast | FY var |
|---|---|---|---|---|---|---|---|---|---|
| Revenue | | | | | | | | | |
| Expenses | | | | | | | | | |
| Net | | | | | | | | | |

## Material variances
| Line | Var (month / YTD) | Cause | Timing or permanent | Action | Owner |
|---|---|---|---|---|---|

## Forecast changes since last month
## Decisions needed
## Data notes (unmapped accounts, pending accruals, reclasses)
```

## Gotchas

- Cash vs accrual: comparing cash payments to an accrual budget creates fake variances in
  months with annual prepayments. Use accrual actuals from the P&L, not bank data.
- Late close: a month reported before accruals are booked shows everything under budget,
  then over next month. Report only closed months and mark preliminary ones.
- New GL accounts appear without a mapping and silently drop out of the totals; the
  unmapped check must be zero.
- Phasing: an annual budget divided by 12 compares badly against seasonal spend. Phase
  the budget by month when it is set.
- Editing the budget to make variances disappear destroys the baseline. Change the
  forecast instead.
- Headcount timing is usually the largest variance driver; track planned vs actual start
  dates separately.

## Verification

- Total actuals on `Actuals` equal the accounting P&L total for each month to the cent.
- Unmapped GL count is zero.
- Variance signs follow the stated convention for both revenue and expense lines.
- Full-year forecast = sum of closed actuals + open forecast months.
