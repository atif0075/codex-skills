# BigQuery cost attribution queries

Read this when you must explain a bill, find repeated expensive query patterns, or size a
reservation. Replace `region-us` with the dataset region. `JOBS_BY_PROJECT` needs
`bigquery.jobs.listAll` on the project; `JOBS_BY_ORGANIZATION` needs organization-level access.
Job history is kept for 180 days.

Convert units consistently: `total_bytes_billed / pow(1024, 4)` is TiB (on-demand is billed per
TiB), `total_slot_ms / 3600000` is slot-hours. Multiply by the current price for the region from
the pricing page rather than hard-coding a rate.

## Cost by user, last 30 days

```sql
select user_email,
       count(*) as jobs,
       round(sum(total_bytes_billed) / pow(1024, 4), 2) as tib_billed,
       round(sum(total_slot_ms) / 3600000, 1) as slot_hours
from `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
where creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and job_type = 'QUERY'
  and statement_type != 'SCRIPT'          -- parent script rows double count their children
group by user_email
order by tib_billed desc;
```

## Repeated expensive patterns (same query shape)

`query_info.query_hashes.normalized_literals` groups queries that differ only in literals.

```sql
select query_info.query_hashes.normalized_literals as query_hash,
       any_value(query) as sample_query,
       count(*) as runs,
       round(sum(total_bytes_billed) / pow(1024, 4), 2) as tib_billed,
       round(avg(total_slot_ms) / 1000, 1) as avg_slot_seconds
from `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
where creation_time >= timestamp_sub(current_timestamp(), interval 14 day)
  and job_type = 'QUERY' and statement_type != 'SCRIPT'
group by query_hash
order by tib_billed desc
limit 25;
```

A pattern with many runs and identical bytes is a candidate for a materialized view, a
scheduled summary table, or dashboard caching.

## Cost by label (team, pipeline, dashboard)

```sql
select l.key, l.value,
       round(sum(total_bytes_billed) / pow(1024, 4), 2) as tib_billed,
       round(sum(total_slot_ms) / 3600000, 1) as slot_hours
from `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT, unnest(labels) as l
where creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and job_type = 'QUERY' and statement_type != 'SCRIPT'
group by 1, 2
order by tib_billed desc;
```

Jobs with no labels do not appear here; compare the total with the per-user query to see how
much spend is unlabelled.

## Which tables are scanned the most

```sql
select concat(t.project_id, '.', t.dataset_id, '.', t.table_id) as table_name,
       count(*) as jobs,
       round(sum(j.total_bytes_billed) / pow(1024, 4), 2) as tib_billed_by_jobs_touching_it
from `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT j, unnest(j.referenced_tables) as t
where j.creation_time >= timestamp_sub(current_timestamp(), interval 30 day)
  and j.job_type = 'QUERY' and j.statement_type != 'SCRIPT'
group by table_name
order by tib_billed_by_jobs_touching_it desc
limit 20;
```

Bytes are per job, not per table, so jobs joining several tables count toward each. Use it to
rank candidates for partitioning and clustering, not as an exact split.

## Full scans of partitioned tables

Jobs that billed a lot against tables that have `require_partition_filter` off are the usual
culprits. Cross-check candidates with a dry run of the job's query.

```sql
select job_id, user_email, total_bytes_billed / pow(1024, 3) as gib_billed, query
from `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT j, unnest(j.referenced_tables) t
where j.creation_time >= timestamp_sub(current_timestamp(), interval 7 day)
  and t.table_id = 'events'
  and j.total_bytes_billed > 500 * pow(1024, 3)
order by gib_billed desc;
```

## Slot usage over time (capacity planning)

```sql
select timestamp_trunc(period_start, hour) as hour,
       -- slot-hours consumed in one hour equal the average number of busy slots in that hour
       round(sum(period_slot_ms) / 3600000, 1) as avg_slots
from `region-us`.INFORMATION_SCHEMA.JOBS_TIMELINE_BY_PROJECT
where period_start >= timestamp_sub(current_timestamp(), interval 7 day)
  and (statement_type != 'SCRIPT' or statement_type is null)
group by hour
order by hour;
```

The p50 of hourly average slots suggests a baseline; the peaks show how much autoscaling
headroom is needed. Compare the on-demand total from the per-user query with slot-hours times
the Edition price before recommending a switch.

## Storage by table

```sql
select table_schema, table_name,
       round(active_logical_bytes / pow(1024, 3), 1) as active_logical_gib,
       round(long_term_logical_bytes / pow(1024, 3), 1) as long_term_logical_gib,
       round(active_physical_bytes / pow(1024, 3), 1) as active_physical_gib,
       round(long_term_physical_bytes / pow(1024, 3), 1) as long_term_physical_gib,
       round(time_travel_physical_bytes / pow(1024, 3), 1) as time_travel_gib
from `region-us`.INFORMATION_SCHEMA.TABLE_STORAGE
order by active_logical_bytes desc
limit 30;
```

A high logical-to-physical ratio favours physical storage billing for that dataset; large
`time_travel_gib` reduces the benefit. Billing model is set per dataset.
