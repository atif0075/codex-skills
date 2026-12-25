# SCD and late-arriving data patterns

Read this when implementing history tracking. Syntax shown is ANSI-ish SQL that works
with small changes on Snowflake, BigQuery, Databricks SQL and Postgres 15+ (`MERGE`).

## Type 2 with a hash diff

Compute a hash of the tracked attributes so change detection is one comparison.

```sql
-- staging: latest source state, one row per natural key
create or replace temporary table stg_customer as
select
    customer_id,
    segment,
    region,
    email,
    md5(coalesce(segment, '') || '|' || coalesce(region, '')) as type2_hash,
    updated_at
from raw.customers
qualify row_number() over (partition by customer_id order by updated_at desc) = 1;
```

`qualify` exists in Snowflake, BigQuery, Databricks and DuckDB; in Postgres wrap the
window in a subquery. Separate tracked (type 2) and overwritten (type 1) columns: only
type 2 columns go into the hash.

Two statements, in one transaction where the engine supports it:

```sql
-- 1. close current rows whose tracked attributes changed
update dim_customer d
set valid_to = s.updated_at, is_current = false
from stg_customer s
where d.customer_id = s.customer_id
  and d.is_current
  and d.type2_hash <> s.type2_hash;

-- 2. insert new versions (new keys plus keys just closed)
insert into dim_customer (customer_key, customer_id, segment, region, email,
                          type2_hash, valid_from, valid_to, is_current)
select
    md5(s.customer_id || '|' || cast(s.updated_at as varchar)),
    s.customer_id, s.segment, s.region, s.email,
    s.type2_hash, s.updated_at, timestamp '9999-12-31', true
from stg_customer s
left join dim_customer d
  on d.customer_id = s.customer_id and d.is_current
where d.customer_id is null;

-- 3. type 1 columns: overwrite on every version
update dim_customer d
set email = s.email
from stg_customer s
where d.customer_id = s.customer_id and d.email is distinct from s.email;
```

Use a far-future `valid_to` rather than null so range predicates stay simple. Pick a
half-open convention, `valid_from <= ts < valid_to`, and use it everywhere.

## dbt snapshots

dbt snapshots implement type 2 for you. Prefer the `timestamp` strategy when the source
has a reliable `updated_at`; use `check` with an explicit column list otherwise. Since
dbt 1.9 snapshots can be configured in YAML, and `snapshot_meta_column_names` renames the
`dbt_valid_from`/`dbt_valid_to` columns. Build the dimension as a model on top of the
snapshot that adds the surrogate key and unknown member; do not expose the snapshot
directly. Hard deletes are ignored unless you configure delete handling
(`hard_deletes: invalidate` or `new_record` in 1.9+; older versions use
`invalidate_hard_deletes`). For dbt specifics beyond this, hand off to `$dbt-models`.

## Point-in-time key lookup for facts

Resolve the surrogate key valid at the event time, falling back to the unknown member:

```sql
select
    coalesce(d.customer_key, '-1') as customer_key,
    o.*
from stg_order_lines o
left join dim_customer d
  on d.customer_id = o.customer_id
 and o.ordered_at >= d.valid_from
 and o.ordered_at <  d.valid_to;
```

Check afterwards that the join did not duplicate rows (overlapping validity ranges in the
dimension are a data bug):

```sql
select customer_id from dim_customer a
join dim_customer b using (customer_id)
where a.customer_key <> b.customer_key
  and a.valid_from < b.valid_to and b.valid_from < a.valid_to;
```

## Late-arriving dimensions (early-arriving facts)

The fact references a customer the dimension has not seen yet.

1. Insert an inferred member: natural key known, attributes "Pending", `is_inferred = true`.
2. Point the fact at that member's key.
3. When the real dimension row arrives, overwrite the inferred row in place (type 1
   style) instead of creating a new version, then clear `is_inferred`.

Alert when inferred members older than a threshold (for example 3 days) remain.

## Late-arriving facts

A fact for last month lands today. Resolve the dimension version by the fact's event
timestamp (lookup above), and if the warehouse has aggregates or snapshots built from
the fact, rebuild the affected partitions rather than appending to today's.

## Type 6 current-value column

Add `current_region` to `dim_customer` and after each load:

```sql
update dim_customer d
set current_region = c.region
from dim_customer c
where c.customer_id = d.customer_id and c.is_current
  and d.current_region is distinct from c.region;
```

Reports then choose `region` (as was) or `current_region` (as is) without a self-join.
