# KPI tree and definitions

## Building the tree

Work top-down from each company goal, then bottom-up to check every leaf is measurable.

1. Goal: "Grow efficiently in the mid-market."
2. Outcome KPI (how we know we are winning): net new ARR from mid-market accounts.
3. Decompose the outcome into an identity where possible, so drivers add or multiply to
   the parent: net new ARR = new + expansion + reactivation - contraction - churn.
4. For each driver, find the input metric a team controls: qualified pipeline created,
   win rate, time to first value, support first-response time.
5. Add counter-metrics to anything that can be gamed: pipeline created (count) paired with
   pipeline-to-win conversion; tickets closed paired with reopen rate.

Identity decompositions (parent = f(children)) are worth the effort: when the parent
moves, the tree shows which child moved it. When an identity is impossible (NPS,
retention), keep the relationship as "influences" and say so in the spec.

### Common decompositions

| Parent | Decomposition |
|---|---|
| Revenue | customers x average revenue per customer |
| New business ARR | qualified opportunities x win rate x average deal size |
| Net revenue retention | (starting ARR + expansion - contraction - churn) / starting ARR |
| Gross margin | (revenue - COGS) / revenue, COGS broken into hosting, support, payment fees |
| Active users | new activated + retained from prior period + resurrected |
| Orders (marketplace) | sessions x conversion rate; or buyers x orders per buyer |
| Burn multiple | net burn / net new ARR |
| CAC payback (months) | S&M spend / (new ARR x gross margin) x 12 |

Formula patterns for SaaS and product metrics are in the free `$saas-metrics` and
`$product-metrics` skills.

## Spec format (`kpi/spec.json`)

```json
{
  "title": "Company KPIs FY2027",
  "timezone": "America/New_York",
  "goals": [
    {"id": "grow", "statement": "Grow efficiently in the mid-market"},
    {"id": "retain", "statement": "Keep the customers we win"}
  ],
  "kpis": [
    {
      "id": "net_new_arr",
      "name": "Net new ARR",
      "goal": "grow",
      "parent": null,
      "tier": 1,
      "owner": "VP Finance",
      "definition": "New + expansion + reactivation ARR minus contraction and churned ARR, by effective date.",
      "unit": "USD",
      "direction": "up",
      "cadence": "weekly",
      "sql": "sql/net_new_arr.sql",
      "target": {"value": 450000, "period": "month", "source": "FY27 plan v3"},
      "thresholds": {"at_risk_pct": 10},
      "bounds": {"min": -5000000, "max": 20000000},
      "sources": [
        {"table": "analytics.fct_arr_movements", "ts_col": "_loaded_at", "max_delay_hours": 26}
      ]
    },
    {
      "id": "win_rate",
      "name": "Win rate (mid-market)",
      "goal": "grow",
      "parent": "net_new_arr",
      "relation": "multiplies",
      "tier": 1,
      "owner": "VP Sales",
      "definition": "Closed-won opportunities / closed opportunities, by close date, mid-market segment.",
      "unit": "percent",
      "direction": "up",
      "cadence": "weekly",
      "sql": "sql/win_rate.sql",
      "target": {"value": 0.24, "period": "quarter", "source": "Sales OKR Q1"},
      "thresholds": {"at_risk_pct": 8},
      "counter_metric": "average_deal_size",
      "sources": [
        {"table": "analytics.fct_opportunities", "ts_col": "_loaded_at", "max_delay_hours": 26}
      ]
    }
  ]
}
```

Field rules (enforced by `scripts/kpi_tree.py validate`):

| Field | Rule |
|---|---|
| `id` | unique, snake_case |
| `goal` | must reference a goal id |
| `parent` | null for top-level KPIs, otherwise an existing KPI id; no cycles |
| `tier` | 1 (main screen) or 2 (drill-down); warn when tier 1 has more than 10 |
| `owner` | a role or person who explains movements |
| `unit` | `USD`/`EUR`/... , `count`, `percent`, `ratio`, `days`, `hours`, `months` |
| `direction` | `up` (higher is better), `down`, or `range` with `target.low`/`target.high` |
| `cadence` | `daily`, `weekly`, `monthly` |
| `sql` | path relative to the spec file; must exist |
| `target.value` | required unless direction is `range` |
| `thresholds.at_risk_pct` | how far from target counts as "at risk" rather than "off track" (default 5) |
| `sources[]` | each with `table`, `ts_col` (load or event timestamp), `max_delay_hours` |
| `relation` | optional: `adds`, `subtracts`, `multiplies`, `divides`, `influences` |
| `counter_metric` | optional KPI id that guards against gaming |

## Definition block

Keep one per KPI in `kpi/definitions.md` (or the metrics catalog if one exists):

```markdown
### Win rate (mid-market)  `win_rate`

- Question: Of the mid-market deals we finished working, what share did we win?
- Formula: count(closed_won) / count(closed_won + closed_lost), by close date
- Grain: opportunity; segment = mid-market (51-1000 employees at creation)
- Time: close_date, company timezone (America/New_York), weeks start Monday
- Includes: new business opportunities only
- Excludes: renewals, expansions, opportunities closed as duplicate or disqualified
- Owner: VP Sales (explains movement); technical owner: RevOps analyst
- Target: 24% for Q1, source: Sales OKR Q1
- Caveats: small weekly denominators (~30) make weekly values noisy; tile shows trailing 4 weeks
- Counter-metric: average deal size
```

## Targets with a time path

A yearly or quarterly target needs a per-period plan to judge status mid-way. Options:

- Linear: plan_t = start + (target - start) x t / T. Simple; wrong for seasonal businesses.
- Seasonal: distribute by last year's share of the total per period.
- Finance plan: use the plan model's monthly numbers directly (best when it exists).

Store the plan per period as a `plan` column in the values export; the review script uses
it in preference to `target.value`.

## Status rules

For direction `up`, with plan or target P and value V, and at-risk band r%:

| Condition | Status |
|---|---|
| V >= P | on track |
| P x (1 - r/100) <= V < P | at risk |
| V < P x (1 - r/100) | off track |

Mirror for `down`. For `range`, on track inside [low, high], at risk within r% outside,
off track beyond. Use the same rules in the BI tool's conditional formatting so the
dashboard and the review doc never disagree.
