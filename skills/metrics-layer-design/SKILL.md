---
name: metrics-layer-design
description: Defines company metrics once and serves them everywhere - inventories metric definitions already living in dashboards, SQL and BI models, finds conflicting versions of the same metric, resolves them with named owners in written decision records, implements the agreed definitions in a semantic layer (dbt Semantic Layer / MetricFlow or Cube, with examples for both), tests them by reconciling against legacy numbers, and publishes a metrics catalog. Use when two dashboards show different revenue or active users, leadership asks "which number is right", a team wants a semantic layer or headless BI, someone asks to "define our metrics properly", "set up MetricFlow" or "set up Cube", or before rebuilding executive reporting.
license: MIT
---

# Metrics Layer Design

Done well means: there is one written definition per company metric, with an owner who
approved it and a decision record explaining any conflict that was resolved; each metric
is implemented once in a semantic layer that BI tools and notebooks query; automated
checks show the semantic-layer numbers match the approved legacy numbers (or differ only
in documented ways); dashboards in scope query the semantic layer rather than their own
SQL; and a metrics catalog lets anyone find a metric's definition, owner, grain,
dimensions and caveats.

## Before you start

| Input | Why |
|---|---|
| The dashboards and reports that matter (exec, board, finance, product) | Inventory starts where numbers are argued about |
| Access to BI definitions: LookML repo, Tableau workbooks (.twb/.twbx), Power BI (.pbix/.pbip), Metabase or Superset via API, saved SQL | Where definitions live today |
| The dbt project (if any) and warehouse access | Implementation target |
| Semantic layer preference or constraints (dbt Cloud plan, self-hosted Cube, BI tool integrations needed) | Drives implementation choice |
| A decision owner for each metric domain (finance for revenue, product for active users) | Conflicts cannot be resolved by engineering |

Hard stops, confirm before:

- Changing what a metric means in a dashboard that people already use for decisions. The
  owner approves the decision record first, and the change is announced with the date.
- Repointing board or finance reporting to the new layer before reconciliation passes for
  at least one full closed period.
- Deploying a semantic layer service (Cube, dbt Cloud Semantic Layer credentials) with
  warehouse credentials broader than read-only on the marts it needs.

## Phase 1 - Inventory what exists

Checklist:

- [ ] Export or check out every BI definition source. Examples:
  - Looker: the LookML repo (`measure:` blocks).
  - Tableau: unzip `.twbx`, then search the `.twb` XML for `<calculation` elements.
  - Power BI: save as `.pbip` (project format) and search the model files for measures, or use Tabular Editor to export measures.
  - Metabase: `curl -s -H "x-api-key: $MB_API_KEY" "$MB_URL/api/card" > metabase_cards.json` (each card has `dataset_query`).
  - Saved SQL, notebooks, dbt models that compute KPIs.
- [ ] Put them under one folder (`metrics-inventory/sources/`), read-only copies.

Run the bundled scanner. It extracts `AGG(expr) AS name` patterns from SQL, LookML
measures and Tableau calculations, normalizes names, and flags names that have more than
one distinct definition:

```bash
python3 scripts/metric_inventory.py scan metrics-inventory/sources \
  --out metrics-inventory/inventory.csv > metrics-inventory/conflicts.md
```

The scanner is a starting point, not a parser of every dialect. Review the CSV: drop
non-metrics (row counts in staging), add metrics it missed (DAX measures, calculated
fields with nested logic), and fill the `used_in` column with the dashboards that show
each one. Then ask the user which 10-25 metrics matter most; metrics layers succeed by
starting small.

Exit gate: a reviewed inventory with, for each top metric, every variant found and where
it is used.

## Phase 2 - Resolve conflicts with owners

For each top metric with more than one variant, reproduce each variant's number for the
same closed period (last full month) so the disagreement is concrete:

```sql
-- Variant A: finance dashboard
select sum(amount) from analytics.fct_orders
where status not in ('cancelled') and ordered_at >= '2026-09-01' and ordered_at < '2026-10-01';
-- Variant B: product dashboard
select sum(amount - coalesce(refund_amount, 0)) from analytics.fct_orders
where ordered_at >= '2026-09-01' and ordered_at < '2026-10-01';
```

Read `references/metric-definitions.md` and write one definition per metric using its
template: business question, formula in words and SQL, grain, time attribution (which
timestamp, which timezone), inclusions and exclusions, currency handling, dimensions it
can be sliced by, owner, and known caveats.

For conflicts, write a decision record (template in the same reference): the variants,
their values for the reference period, the difference explained in rows, the decision,
and whether the losing variant survives under a different name (often it should:
"gross bookings" and "net revenue" are both legitimate, they just must not share a name).

Exit gate: each top metric has a definition approved by its owner (PR approval or
signed-off doc) and each conflict has a decision record. Do not implement before this.

## Phase 3 - Choose the implementation

| Situation | Choice |
|---|---|
| dbt project exists, dbt Cloud available, BI tools with dbt SL integration | dbt Semantic Layer (MetricFlow) |
| dbt Core only, need metrics in notebooks / CI checks, BI queries marts | MetricFlow locally for definitions and tests; publish metrics as dbt models or saved queries exported to tables |
| Need an API (REST/GraphQL/SQL) for apps and many BI tools, caching, multi-tenant | Cube (self-hosted or Cube Cloud) on top of dbt marts |
| Single BI tool, no plans to change | That tool's semantic model (LookML, Power BI dataset) - still apply Phases 1-2 and 5-7 |

Read `references/semantic-layer-implementation.md` before writing YAML. It has full
MetricFlow and Cube examples, the time spine requirement, join/entity design, and the
pitfalls of each.

Design rules that hold regardless of tool:

- Metrics are built on marts with a declared grain, never on staging models.
- Entities (join keys) are declared once; fan-out joins (one-to-many into a sum) are the
  most common cause of inflated metrics.
- Every metric has one default time dimension and states its timezone.
- Ratios are defined as ratio metrics (sum of numerator over sum of denominator), never
  as averages of a pre-computed ratio column.

Exit gate: the user agrees to the implementation choice, and the semantic models (tables,
grain, entities) are listed for the top metrics.

## Phase 4 - Implement

MetricFlow (abbreviated; full version in the reference):

```yaml
semantic_models:
  - name: orders
    model: ref('fct_orders')
    defaults:
      agg_time_dimension: ordered_at
    entities:
      - name: order
        type: primary
        expr: order_id
      - name: customer
        type: foreign
        expr: customer_id
    dimensions:
      - name: ordered_at
        type: time
        type_params:
          time_granularity: day
      - name: status
        type: categorical
    measures:
      - name: net_amount
        agg: sum
        expr: amount - coalesce(refund_amount, 0)
      - name: orders
        agg: count
        expr: order_id

metrics:
  - name: net_revenue
    label: Net revenue
    description: "Order amount minus refunds, excluding cancelled orders. Owner: Finance. See catalog."
    type: simple
    type_params:
      measure: net_amount
    filter: |
      {{ Dimension('order__status') }} != 'cancelled'
```

Validate and query:

```bash
dbt parse
mf validate-configs                                     # dbt Core with dbt-metricflow installed
mf query --metrics net_revenue --group-by metric_time__month --start-time 2026-09-01 --end-time 2026-09-30
# dbt Cloud CLI equivalents
dbt sl validate
dbt sl query --metrics net_revenue --group-by metric_time__month
```

Cube (abbreviated):

```yaml
cubes:
  - name: orders
    sql_table: analytics.fct_orders
    dimensions:
      - name: order_id
        sql: order_id
        type: number
        primary_key: true
      - name: status
        sql: status
        type: string
      - name: ordered_at
        sql: ordered_at
        type: time
    measures:
      - name: net_revenue
        sql: "amount - coalesce(refund_amount, 0)"
        type: sum
        filters:
          - sql: "{CUBE}.status != 'cancelled'"
```

Implement metrics in the order of the top list, one PR per domain, each PR including the
definition text from Phase 2 in the `description`.

## Phase 5 - Test

Three layers of tests:

1. Config validation in CI: `mf validate-configs` (or `dbt sl validate`) / Cube's schema
   compile on startup. Fail the PR on errors.
2. Data tests on the underlying marts: primary key unique and not null for every
   semantic model's primary entity (fan-out protection), accepted values on dimensions
   used in metric filters.
3. Reconciliation against the approved legacy numbers. Export both to CSV with the same
   keys (for example month and region) and compare:

```bash
mf query --metrics net_revenue --group-by metric_time__month,customer__region \
  --start-time 2026-01-01 --end-time 2026-09-30 --csv metrics-inventory/new_net_revenue.csv
python3 scripts/metric_inventory.py reconcile metrics-inventory/legacy_net_revenue.csv \
  metrics-inventory/new_net_revenue.csv --keys metric_time__month,customer__region \
  --legacy-col net_revenue --new-col net_revenue --tolerance-pct 0.1
```

Rename columns in one of the files so keys match before comparing. Exit code 1 means rows
outside tolerance; each must be explained by a decision record (for example, the old
dashboard included cancelled orders) or fixed.

Keep the reconciliation as a scheduled job for the first two closed periods after launch.

Exit gate: config validation in CI, PK tests on every semantic model, and reconciliation
passing (or every difference documented) for the top metrics over at least 3 closed periods.

## Phase 6 - Catalog and rollout

Generate the metrics catalog (template in `references/metric-definitions.md`) as a
Markdown page in the repo or the team's wiki, one section per metric: definition, owner,
formula, grain, default time dimension and timezone, allowed dimensions, caveats, where it
is used, decision records, and the semantic layer name to query it by.

Rollout:

1. Repoint one dashboard per domain to the semantic layer; compare with the old one side
   by side for one period.
2. Announce changed definitions with the decision record link and the effective date.
3. Mark legacy dashboards or fields as deprecated in the BI tool (title prefix, folder).
4. Add a CI rule or review checklist item: new KPI SQL in BI is rejected if the metric
   exists in the semantic layer.

## Phase 7 - Proof: fill the report

Fill `templates/report.md`: inventory counts (definitions found, distinct metrics,
conflicts), decision records with owner approvals, implementation file list, validation
output, reconciliation results per metric and period, dashboards repointed, and the
catalog link. Report remaining conflicts and unmigrated dashboards honestly.

## Pitfalls

- Implementing before definitions are agreed. The layer then encodes one team's opinion and
  the argument restarts.
- Sums across a one-to-many join (orders joined to order_items) inflating revenue.
  Declare entities and grain; test primary keys.
- Averages of ratios ("average conversion rate" of daily rates) instead of ratio metrics.
- Timezone and attribution timestamp drift: finance books revenue by invoice date in the
  company timezone, product by event time in UTC. Both can be right; they cannot share a name.
- Letting every metric be sliced by every dimension. Some dimensions are wrong for some
  metrics (MRR by order channel); list allowed dimensions in the catalog.
- Reconciling only the total. Totals can match while every region is wrong; reconcile by
  the main dimensions.
- Treating the semantic layer as the place to fix bad marts. Fix grain and keys in dbt
  first (`$dbt-models`).

Hand off: metric formula patterns for SaaS (MRR, churn, NRR) to `$saas-metrics`; product
metrics (activation, retention) to `$product-metrics`; dashboard layout once metrics are
served to `$dashboard-design`; complex SQL for legacy variants to `$sql-for-analytics`.
