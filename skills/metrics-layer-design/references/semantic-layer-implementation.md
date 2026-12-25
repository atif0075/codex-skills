# Semantic layer implementation

Read before Phase 4. Covers MetricFlow (dbt Semantic Layer) and Cube, with the parts that
most often go wrong.

Version note: the YAML below is the MetricFlow spec used by dbt Core / dbt Cloud releases
1.6 through 1.10 (`semantic_models:` and top-level `metrics:`). dbt has been introducing a
newer, more compact spec alongside the Fusion engine. If `dbt parse` on the user's project
rejects these keys or warns about them, translate to the spec that version documents; the
concepts (entities, dimensions, measures, metric types) carry over.

## MetricFlow

### Install (dbt Core)

```bash
pip install "dbt-metricflow[dbt-snowflake]"   # or [dbt-bigquery], [dbt-databricks], [dbt-postgres], [dbt-redshift]
mf --help
```

dbt Cloud users use the Cloud CLI's `dbt sl ...` commands instead and do not need the
local package.

### Time spine

MetricFlow needs a time spine model to compute cumulative metrics, offsets and gap
filling. On dbt 1.9+ declare it in YAML:

```sql
-- models/marts/metricflow_time_spine.sql
{{ config(materialized='table') }}
with days as (
    {{ dbt.date_spine('day', "cast('2018-01-01' as date)", "cast('2030-12-31' as date)") }}
)
select cast(date_day as date) as date_day from days
```

```yaml
models:
  - name: metricflow_time_spine
    time_spine:
      standard_granularity_column: date_day
    columns:
      - name: date_day
        granularity: day
```

Older versions find the model by the name `metricflow_time_spine` with a `date_day` column.

### Semantic models

One semantic model per mart with a clear grain. Example set for an e-commerce company:

```yaml
semantic_models:
  - name: orders
    description: One row per order. Grain = order_id.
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
      - name: channel
        type: categorical
    measures:
      - name: gross_amount
        agg: sum
        expr: amount
      - name: net_amount
        agg: sum
        expr: amount - coalesce(refund_amount, 0)
      - name: order_count
        agg: count
        expr: order_id
      - name: ordering_customers
        agg: count_distinct
        expr: customer_id

  - name: customers
    description: One row per customer. Grain = customer_id.
    model: ref('dim_customers')
    defaults:
      agg_time_dimension: first_ordered_at
    entities:
      - name: customer
        type: primary
        expr: customer_id
    dimensions:
      - name: region
        type: categorical
      - name: first_ordered_at
        type: time
        type_params:
          time_granularity: day
      - name: is_b2b
        type: categorical
    measures:
      - name: new_customers
        agg: count_distinct
        expr: customer_id
```

Entity types: `primary` (unique, one per row), `unique` (unique but may be missing),
`foreign` (many rows per value), `natural` (for slowly changing dimensions). Joins go from
foreign to primary/unique only, which is what prevents fan-out. Dimensions of another
semantic model are reached through the entity: `customer__region`.

### Metric types

```yaml
metrics:
  - name: net_revenue
    label: Net revenue
    description: Order amount minus refunds, cancelled orders excluded. Owner Finance.
    type: simple
    type_params:
      measure: net_amount
    filter: |
      {{ Dimension('order__status') }} != 'cancelled'

  - name: orders
    label: Orders
    type: simple
    type_params:
      measure: order_count
    filter: |
      {{ Dimension('order__status') }} != 'cancelled'

  - name: average_order_value
    label: Average order value
    description: Net revenue divided by orders. A ratio of sums, not an average of per-day ratios.
    type: ratio
    type_params:
      numerator: net_revenue
      denominator: orders

  - name: net_revenue_mom_growth
    label: Net revenue growth, month over month
    type: derived
    type_params:
      expr: (net_revenue - net_revenue_prev) / nullif(net_revenue_prev, 0)
      metrics:
        - name: net_revenue
        - name: net_revenue
          offset_window: 1 month
          alias: net_revenue_prev

  - name: cumulative_net_revenue_ytd
    label: Net revenue, year to date
    type: cumulative
    type_params:
      measure: net_amount
      cumulative_type_params:
        grain_to_date: year
```

(On releases before 1.9, cumulative metrics take `grain_to_date` or `window` directly
under `type_params`.)

Conversion metrics (`type: conversion`) express funnels like "visited then purchased
within 7 days" between two measures sharing an entity; use them for activation metrics
instead of hand-written funnel SQL.

### Saved queries and exports

Freeze an approved cut of metrics for BI tools without native integration:

```yaml
saved_queries:
  - name: exec_monthly
    query_params:
      metrics: [net_revenue, orders, average_order_value]
      group_by: ["TimeDimension('metric_time', 'month')", "Dimension('customer__region')"]
    exports:
      - name: exec_monthly
        config:
          export_as: table
          schema: metrics
```

Exports run in dbt Cloud jobs; on dbt Core, run `mf query --saved-query exec_monthly --csv`
from the orchestrator or build an equivalent dbt model.

### Testing MetricFlow

- `mf validate-configs` runs parsing, semantic validations and warehouse validations (it
  issues queries to check columns exist). Run it in CI with a CI target.
- `mf query --explain` prints the generated SQL; review it once per metric for joins and
  filters.
- Reconcile with legacy numbers using `scripts/metric_inventory.py reconcile`.

## Cube

### Data model

```yaml
cubes:
  - name: orders
    sql_table: analytics.fct_orders
    joins:
      - name: customers
        sql: "{CUBE}.customer_id = {customers}.customer_id"
        relationship: many_to_one
    dimensions:
      - name: order_id
        sql: order_id
        type: number
        primary_key: true
      - name: status
        sql: status
        type: string
      - name: channel
        sql: channel
        type: string
      - name: ordered_at
        sql: ordered_at
        type: time
    measures:
      - name: net_revenue
        title: Net revenue
        description: Order amount minus refunds, cancelled orders excluded. Owner Finance.
        sql: "amount - coalesce(refund_amount, 0)"
        type: sum
        filters:
          - sql: "{CUBE}.status != 'cancelled'"
      - name: orders
        type: count
        filters:
          - sql: "{CUBE}.status != 'cancelled'"
      - name: average_order_value
        sql: "{net_revenue} / nullif({orders}, 0)"
        type: number

  - name: customers
    sql_table: analytics.dim_customers
    dimensions:
      - name: customer_id
        sql: customer_id
        type: number
        primary_key: true
      - name: region
        sql: region
        type: string

views:
  - name: revenue
    cubes:
      - join_path: orders
        includes: [net_revenue, orders, average_order_value, ordered_at, channel, status]
      - join_path: orders.customers
        includes: [region]
```

Every cube must declare a `primary_key` dimension; Cube uses it to deduplicate measures
across one-to-many joins. `relationship` values: `one_to_one`, `one_to_many`, `many_to_one`.
Expose views, not raw cubes, to BI users so they only see curated members.

### Pre-aggregations

```yaml
    pre_aggregations:
      - name: revenue_by_day
        measures: [net_revenue, orders]
        dimensions: [channel, status]
        time_dimension: ordered_at
        granularity: day
        partition_granularity: month
        refresh_key:
          every: 1 hour
```

Add only for measured slow queries; each one is another place numbers can be stale.
Surface freshness in dashboards that use them.

### Querying and testing Cube

```bash
curl -s -H "Authorization: $CUBE_TOKEN" -G "$CUBE_URL/cubejs-api/v1/load" \
  --data-urlencode 'query={"measures":["revenue.net_revenue"],"timeDimensions":[{"dimension":"revenue.ordered_at","granularity":"month","dateRange":["2026-01-01","2026-09-30"]}],"dimensions":["revenue.region"]}' \
  | python3 -c 'import json,sys,csv; d=json.load(sys.stdin)["data"]; w=csv.DictWriter(sys.stdout, fieldnames=list(d[0].keys())); w.writeheader(); w.writerows(d)' > new_net_revenue.csv
```

Then reconcile with `scripts/metric_inventory.py reconcile`. The `/v1/sql` endpoint
returns the generated SQL for review.

## Choosing grain and entities: checklist

- [ ] Each semantic model/cube maps to exactly one mart with a tested primary key.
- [ ] No measure sits on a table joined in at a finer grain than the metric's grain.
- [ ] Every dimension used in a metric filter has accepted-values tests on the mart.
- [ ] Every time dimension states its timezone in the description.
- [ ] Ratios are ratio/derived metrics over sums, not stored ratio columns.
