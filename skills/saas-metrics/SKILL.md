---
name: saas-metrics
description: Calculates and explains SaaS metrics from billing data - MRR and ARR movement bridges (new, expansion, contraction, churn, reactivation), logo and revenue churn, gross and net revenue retention, cohort tables, ARPA, LTV, CAC, payback, quick ratio, burn multiple and Rule of 40 - with stated definitions that reconcile. Use when asked to compute MRR, churn or NRR from Stripe or a subscriptions export, build a SaaS metrics dashboard, check investor-deck numbers, or explain why two churn figures disagree.
license: MIT
---

# SaaS metrics

The standard: every number has a written definition, the MRR bridge reconciles to the
penny (start + new + reactivation + expansion - contraction - churn = end), and nobody
compares a monthly rate to an annual one. Most disputes about churn are definition
disputes; settle the definition first.

## Workflow

1. Get raw data, not someone's dashboard: subscription or invoice line items with
   customer id, plan, amount, billing interval, discount, start/end dates, status. From
   Stripe that is subscriptions and subscription items (or invoice lines); export via the
   Dashboard, Sigma, or the API (network access required).
2. Read any existing metric definitions (metrics doc, dbt models, `AGENTS.md`). Match
   them unless they are wrong, and say so explicitly if you change one.
3. Normalise to one row per customer per month with MRR (see rules below).
4. Build the MRR movement bridge and check that it reconciles.
5. Derive retention, unit economics and efficiency metrics from the bridge.
6. Report each metric with its formula, period and data cut-off date.

## MRR normalisation rules

| Item | Treatment |
|---|---|
| Annual or multi-year plan | Contract value / months in term, every month of the term |
| Discounts and coupons | Subtract; a 100% coupon means 0 MRR (not a paying customer) |
| Free trials, free plans | 0 MRR; track separately as pipeline |
| One-off fees (setup, services) | Exclude from MRR; report as non-recurring revenue |
| Usage / metered billing | Report separately or use trailing 3-month average; state which |
| Taxes, VAT | Exclude |
| Failed payments / past due | Keep in MRR during the dunning window, then churn; state the window |
| Currency | Convert at a fixed rate per period so FX moves do not appear as expansion |
| Paused subscriptions | 0 MRR while paused; returning counts as reactivation |

## MRR movement bridge

For each customer, compare this month's MRR to last month's:

| Last month | This month | Movement |
|---|---|---|
| 0, never paid before | > 0 | New |
| 0, paid before | > 0 | Reactivation |
| > 0 | higher | Expansion |
| > 0 | lower but > 0 | Contraction |
| > 0 | 0 | Churn |

Run the bundled script on a CSV of `customer_id,month,mrr` to produce the bridge, monthly
logo churn, GRR, NRR and optional cohort retention; it exits non-zero if the bridge does
not reconcile:

```bash
python3 scripts/mrr_movements.py subscriptions.csv --cohorts
```

The same logic in SQL (Postgres), given a `customer_month_mrr` table with a row for every
customer-month (zero-filled):

```sql
select month,
  sum(case when prev_mrr = 0 and mrr > 0 and not paid_before then mrr else 0 end) as new_mrr,
  sum(case when prev_mrr = 0 and mrr > 0 and paid_before     then mrr else 0 end) as reactivation_mrr,
  sum(case when prev_mrr > 0 and mrr > prev_mrr then mrr - prev_mrr else 0 end)    as expansion_mrr,
  sum(case when prev_mrr > 0 and mrr > 0 and mrr < prev_mrr then prev_mrr - mrr else 0 end) as contraction_mrr,
  sum(case when prev_mrr > 0 and mrr = 0 then prev_mrr else 0 end)                    as churned_mrr
from (
  select customer_id, month, mrr,
    coalesce(lag(mrr) over w, 0) as prev_mrr,
    coalesce(max(case when mrr > 0 then 1 else 0 end) over (w rows between unbounded preceding and 1 preceding), 0) = 1 as paid_before
  from customer_month_mrr
  window w as (partition by customer_id order by month)
) t
group by month order by month;
```

## Definitions to use (state them in the report)

| Metric | Formula | Notes |
|---|---|---|
| ARR | MRR x 12 | Only recurring revenue; never annualise one-off or usage spikes |
| ARPA | MRR / paying customers | Per account, not per seat |
| Logo churn (monthly) | Customers lost in month / customers at start of month | Exclude customers acquired during the month from the denominator |
| Gross MRR churn (monthly) | (Contraction + churn) / starting MRR | |
| Net MRR churn (monthly) | (Contraction + churn - expansion - reactivation) / starting MRR | Can be negative |
| GRR (annual, cohort) | MRR now from customers active 12 months ago, each capped at their MRR then / their MRR 12 months ago | Max 100% |
| NRR (annual, cohort) | MRR now from customers active 12 months ago / their MRR 12 months ago | Includes expansion; excludes new customers |
| LTV | ARPA x gross margin % / monthly revenue churn rate | Cap the lifetime (for example 5 years) when churn is tiny |
| CAC | Fully loaded sales + marketing spend in period / new customers in period | Include salaries, tools, agencies; lag spend by the sales cycle if long |
| CAC payback (months) | CAC / (ARPA x gross margin %) | |
| Quick ratio | (New + expansion + reactivation) / (contraction + churn) | Monthly MRR |
| Magic number | (Quarter revenue - prior quarter revenue) x 4 / prior quarter S&M spend | |
| Burn multiple | Net burn / net new ARR, same period | |
| Rule of 40 | Revenue growth % + profit margin % (state EBITDA or FCF) | Annual figures |

Monthly to annual: annual retention = (1 - monthly churn)^12. A 3% monthly churn is about
69% annual retention, not 64%. Never multiply monthly churn by 12.

## Rough benchmarks

Use only as context, label them as such, and cite the source if the user wants them in a
deck. They vary widely by segment, contract size and stage.

| Metric | SMB / self-serve | Mid-market / enterprise |
|---|---|---|
| Monthly logo churn | 3-7% common | under 1-2% |
| NRR | 90-105% | 110-130%+ for strong performers |
| GRR | 80-90% | 90%+ |
| CAC payback | under 12 months | 12-24 months |
| LTV:CAC | 3:1 or better is the usual target | same |
| Burn multiple | under 1.5 is efficient; above 2 is a warning | same |

## Cohort analysis

- Cohort by first paid month (not signup month), then track logo retention and revenue
  retention separately; revenue cohorts above 100% show expansion.
- Read diagonals to spot a product or pricing change that affected every cohort at once,
  and rows to compare acquisition channels or plan tiers.
- Small cohorts (under ~30 customers) swing wildly; show n beside every row.
- Right-censor: a cohort that is 3 months old has no month-12 value. Leave it blank,
  never 0.

## Gotchas

- Upgrades processed as cancel-and-resubscribe show up as churn plus new. Merge by
  customer, not by subscription id.
- Customers with several subscriptions must be summed before the bridge, or a plan
  switch looks like churn and new on the same day.
- Annual plans churn only at renewal; monthly logo churn on a mostly-annual base looks
  artificially low. Report renewal rate for annual contracts instead.
- Blended CAC including organic signups flatters paid channels. Show paid CAC separately
  when marketing spend decisions depend on it.
- NRR computed on a trailing-month basis and annualised by x12 is not NRR. Use the
  12-month cohort definition.
- Investor-facing numbers: present definitions next to every figure. Inflated metrics in
  a fundraise create real liability; do not tune definitions to make a number look better.

## Verification

- Bridge reconciles every month (the script enforces this).
- Ending MRR for the latest month matches the billing system's own MRR figure within the
  difference explained by normalisation rules; list those differences.
- Spot-check five customers by hand across a plan change, a discount, an annual renewal,
  a churn and a reactivation.

## Output template

```markdown
## SaaS metrics - <period>, data through <date>
| Metric | Value | Prior period | Definition |
|---|---|---|---|
| MRR | | | normalised per rules above |
| Net new MRR | | | new + reactivation + expansion - contraction - churn |
| Logo churn (monthly avg) | | | |
| GRR / NRR (12-month cohort) | | | |
| CAC / payback | | | |
| Burn multiple | | | |

**Drivers:** <2-4 bullets: what moved and why, with customer or segment evidence>
**Data caveats:** <normalisation choices, missing data, FX handling>
```
