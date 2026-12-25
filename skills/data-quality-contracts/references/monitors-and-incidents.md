# Warehouse monitors and the incident path

SQL patterns for the four warehouse checks, a results table that makes them auditable,
and the incident runbook template.

## A results table

Write every check result to one table. It gives you history for false-positive tuning and
the evidence the report needs.

```sql
create table if not exists data_contracts.check_results (
  checked_at     timestamp      not null,
  contract       varchar        not null,
  contract_version varchar      not null,
  check_type     varchar        not null,   -- schema | semantic | freshness | volume
  check_name     varchar        not null,
  status         varchar        not null,   -- pass | warn | fail | error
  observed       varchar,                   -- the number or detail observed
  threshold      varchar,
  rows_checked   bigint
);
```

## Schema check

```sql
-- Expected columns come from the contract; generate this VALUES list from the YAML
with expected(column_name, expected_type) as (
  select * from (values
    ('ORDER_ID','NUMBER'), ('CUSTOMER_ID','NUMBER'), ('STATUS','TEXT'),
    ('AMOUNT','NUMBER'), ('CURRENCY','TEXT'), ('PLACED_AT','TIMESTAMP_TZ')
  ) as t(column_name, expected_type)
),
actual as (
  select column_name, data_type
  from raw.information_schema.columns
  where table_schema = 'RAW_SHOP' and table_name = 'ORDERS'
)
select e.column_name,
       e.expected_type,
       a.data_type as actual_type,
       case when a.column_name is null then 'missing'
            when a.data_type <> e.expected_type then 'type_changed'
            else 'ok' end as result
from expected e
left join actual a on a.column_name = e.column_name
where a.column_name is null or a.data_type <> e.expected_type;
```

Zero rows means pass. Snowflake reports `TEXT` for VARCHAR and `NUMBER` for integers in
`information_schema.columns.data_type`; BigQuery uses `INFORMATION_SCHEMA.COLUMNS` per
dataset (`project.dataset.INFORMATION_SCHEMA.COLUMNS`) with types like `INT64`, `STRING`;
Postgres reports `bigint`, `text`, `timestamp with time zone`. Build the expected list
per warehouse using the type table in `contract-spec.md`.

## Semantic checks

Check over the most recent load window only, to keep cost flat:

```sql
select
  count(*) as rows_checked,
  sum(case when status not in ('placed','paid','shipped','cancelled','refunded') then 1 else 0 end) as enum_violations,
  sum(case when amount < 0 or amount > 1000000 then 1 else 0 end)                          as range_violations,
  sum(case when refund_amount > amount then 1 else 0 end)                                   as refund_above_amount,
  sum(case when status = 'shipped' and shipped_at is null then 1 else 0 end)                as shipped_without_time
from raw_shop.orders
where _loaded_at >= dateadd(hour, -1, current_timestamp());
```

Compare each violation count divided by `rows_checked` with the rule's `tolerance_pct`.

## Freshness

```sql
select
  max(placed_at)                                                as latest_event,
  datediff(minute, max(placed_at), current_timestamp())         as delay_minutes,
  max(_loaded_at)                                               as latest_load,
  datediff(minute, max(_loaded_at), current_timestamp())        as load_delay_minutes
from raw_shop.orders;
```

Check both: `load_delay_minutes` catches a stalled connector, `delay_minutes` catches a
connector that loads but the producer stopped writing (or writes with a broken clock).
Account for quiet hours: a B2B app may legitimately have no orders at 3am, so apply the
freshness SLA only in business hours or use a longer threshold overnight, and write that
into the contract.

BigQuery: `timestamp_diff(current_timestamp(), max(placed_at), minute)`. Postgres:
`extract(epoch from now() - max(placed_at)) / 60`.

## Volume

Compare today's count with the median of the same weekday over the previous 4-8 weeks:

```sql
with daily as (
  select date_trunc('day', placed_at) as d, count(*) as n
  from raw_shop.orders
  where placed_at >= dateadd(day, -57, current_date())
  group by 1
),
today as (select n from daily where d = dateadd(day, -1, current_date())),
baseline as (
  select median(n) as med
  from daily
  where dayofweek(d) = dayofweek(dateadd(day, -1, current_date()))
    and d < dateadd(day, -1, current_date())
)
select t.n as yesterday_rows, b.med as baseline_median,
       round(100 * (t.n - b.med) / nullif(b.med, 0), 1) as change_pct
from today t cross join baseline b;
```

Check yesterday (a complete day), not today. Fail when `yesterday_rows < min_rows` or
`abs(change_pct) > max_change_pct`. On BigQuery, use
`approx_quantiles(n, 2)[offset(1)]` for the median and `extract(dayofweek from d)`.
Holidays will trip this; keep a small `calendar_exceptions` table and skip those dates.

## Routing alerts

The alert must carry: contract name and version, check name, observed vs threshold, the
query to reproduce, the runbook link, and the producer owner. Example Slack payload sent
from the orchestrator (`curl -X POST -H 'Content-type: application/json' --data @alert.json "$SLACK_WEBHOOK_URL"`):

```json
{
  "text": ":red_circle: Contract shop.orders v1.2.0 failed: freshness",
  "blocks": [
    {"type": "section", "text": {"type": "mrkdwn",
      "text": "*shop.orders* `freshness` failed\nobserved: 142 min delay, threshold: 60 min\nowner: checkout (#checkout-oncall)\n<https://wiki.example/runbooks/shop-orders|Runbook>"}}
  ]
}
```

Severity mapping: schema and freshness failures page the producer on-call during their
support hours; semantic and volume failures above tolerance open a ticket and post in the
producer channel, and page only if a consumer marked the dataset as critical in the
contract.

## Runbook template (one per contract)

```markdown
# Runbook: shop.orders contract

Owner: checkout team (#checkout-oncall)  Consumers: finance-analytics (#fin-data)

## Confirm
1. Re-run the failing check query (linked in the alert) to rule out a transient read.
2. Check producer deploys in the last 24h: <deploy log link>.
3. Check the connector / CDC status: <link>.

## Contain
- Stop downstream builds: `dbt build --exclude source:shop+` in the next scheduled run,
  or set the orchestrator variable `shop_orders_circuit_open=true`.
- Post in #fin-data that numbers depending on orders are paused, with the time of last good data.

## Fix
- Producer bug: roll back or hotfix; then backfill affected rows.
- Contract wrong (legitimate business change): open a contract PR with a version bump,
  consumer owner approves, then update checks.
- Connector stalled: restart per connector docs; confirm lag returns to normal.

## Recover
- Backfill window: <how to reload the affected period>.
- Re-run checks, then re-enable downstream builds.
- Record the incident: cause, detection delay, time to recover, contract change if any.
```

## False-positive tuning

After a week of runs, query the results table:

```sql
select contract, check_name,
       count_if(status = 'fail') as fails,
       count(*) as runs
from data_contracts.check_results
where checked_at >= dateadd(day, -7, current_timestamp())
group by 1, 2
order by fails desc;
```

For each fail, label it actionable or noise in the incident log. Noise gets fixed by a
contract change (with version bump and consumer approval), never by silently editing the
check SQL.
