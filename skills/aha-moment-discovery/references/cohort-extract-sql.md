# Cohort extract recipes

All recipes produce the two files `scripts/aha_candidates.py` reads:

```
users.csv   user_id, signup_at, [segment columns...]
events.csv  user_id, event, timestamp
```

Parameters used below: activation window 7 days, retention window day 28 to day 35,
cohort signups from 2026-01-01 to the cut-off minus 35 days. Change all three together.

## Postgres (or any warehouse with Postgres syntax, e.g. Redshift with small changes)

```sql
-- 1. Cohort
CREATE TEMP TABLE cohort AS
SELECT
  encode(sha256((u.id::text || 'SALT_FROM_USER')::bytea), 'hex') AS user_key,
  u.id                                                           AS raw_id,
  u.created_at                                                   AS signup_at,
  COALESCE(u.signup_channel, 'unknown')                          AS channel,
  COALESCE(u.plan, 'free')                                       AS plan
FROM app.users u
WHERE u.created_at >= '2026-01-01'
  AND u.created_at <  (SELECT MAX(timestamp) FROM analytics.events) - INTERVAL '35 days'
  AND u.email NOT ILIKE '%@yourcompany.com'
  AND NOT COALESCE(u.is_internal, false);

\copy (SELECT user_key AS user_id, signup_at, channel, plan FROM cohort) TO 'users.csv' CSV HEADER

-- 2. Events in the two windows only (psql's \copy must be on one line, so use a temp view)
CREATE TEMP VIEW aha_events AS
  SELECT c.user_key AS user_id, e.event, e.timestamp
  FROM cohort c
  JOIN analytics.events e ON e.user_id = c.raw_id
  WHERE (e.timestamp >= c.signup_at AND e.timestamp < c.signup_at + INTERVAL '7 days')
     OR (e.timestamp >= c.signup_at + INTERVAL '28 days' AND e.timestamp < c.signup_at + INTERVAL '35 days');

\copy (SELECT * FROM aha_events) TO 'events.csv' CSV HEADER
```

`\copy` runs client-side in `psql`, so it needs no superuser rights. Use a read replica.

## BigQuery

```sql
DECLARE cutoff TIMESTAMP DEFAULT (SELECT MAX(event_ts) FROM `proj.analytics.events`);

CREATE TEMP TABLE cohort AS
SELECT
  TO_HEX(SHA256(CONCAT(CAST(id AS STRING), 'SALT_FROM_USER'))) AS user_key,
  id AS raw_id, created_at AS signup_at,
  IFNULL(signup_channel, 'unknown') AS channel, IFNULL(plan, 'free') AS plan
FROM `proj.app.users`
WHERE created_at >= TIMESTAMP '2026-01-01'
  AND created_at < TIMESTAMP_SUB(cutoff, INTERVAL 35 DAY)
  AND NOT ENDS_WITH(LOWER(email), '@yourcompany.com');

SELECT c.user_key AS user_id, e.event_name AS event, e.event_ts AS timestamp
FROM cohort c
JOIN `proj.analytics.events` e ON e.user_id = c.raw_id
WHERE (e.event_ts >= c.signup_at AND e.event_ts < TIMESTAMP_ADD(c.signup_at, INTERVAL 7 DAY))
   OR (e.event_ts >= TIMESTAMP_ADD(c.signup_at, INTERVAL 28 DAY)
       AND e.event_ts < TIMESTAMP_ADD(c.signup_at, INTERVAL 35 DAY));
```

Export with `bq query --use_legacy_sql=false --format=csv --max_rows=100000000 '...' > events.csv`
or, for large results, `EXPORT DATA OPTIONS(uri='gs://bucket/aha/events-*.csv', format='CSV', header=true) AS SELECT ...`
and concatenate the shards (keep only the first header).

GA4 BigQuery export: events live in `events_*` with `event_name`,
`TIMESTAMP_MICROS(event_timestamp)` and `user_pseudo_id` (or `user_id` if you set it).
Use `user_id` when the product logs users in; pseudo ids split one person across devices.

## Snowflake

```sql
SET cutoff = (SELECT MAX(timestamp) FROM analytics.events);

CREATE TEMPORARY TABLE cohort AS
SELECT SHA2(id::string || 'SALT_FROM_USER', 256) AS user_key, id AS raw_id,
       created_at AS signup_at, COALESCE(signup_channel, 'unknown') AS channel,
       COALESCE(plan, 'free') AS plan
FROM app.users
WHERE created_at >= '2026-01-01'
  AND created_at < DATEADD(day, -35, $cutoff);

SELECT c.user_key AS user_id, e.event, e.timestamp
FROM cohort c JOIN analytics.events e ON e.user_id = c.raw_id
WHERE (e.timestamp >= c.signup_at AND e.timestamp < DATEADD(day, 7, c.signup_at))
   OR (e.timestamp >= DATEADD(day, 28, c.signup_at) AND e.timestamp < DATEADD(day, 35, c.signup_at));
```

Download with SnowSQL: `snowsql -q "<query>" -o output_format=csv -o header=true -o friendly=false -o timing=false > events.csv`.

## B2B: workspace grain

Replace the user cohort with workspaces and map each event to its workspace:

```sql
SELECT w.workspace_key AS user_id, e.event, e.timestamp
FROM ws_cohort w
JOIN app.memberships m ON m.workspace_id = w.raw_id
JOIN analytics.events e ON e.user_id = m.user_id
WHERE ...same two windows relative to w.signup_at...
```

If events already carry `workspace_id` (Segment `group` calls, PostHog groups,
Amplitude groups), join on that instead; membership joins double-count users in
several workspaces.

## PostHog (HogQL)

In PostHog's SQL editor (HogQL), person properties and events are queryable directly:

```sql
SELECT person_id AS user_id, event, timestamp
FROM events
WHERE timestamp >= toDateTime('2026-01-01')
  AND event NOT IN ('$pageview', '$pageleave', '$autocapture')
```

Build the cohort from the earliest occurrence of your signup event per `person_id`
(`min(timestamp)` grouped by person), then filter windows in a second query or locally.
Exclude `$`-prefixed autocapture events from the candidate list; they describe UI, not value.

## Amplitude and Mixpanel

Both offer raw event export (Amplitude Export API returns zipped JSON per hour;
Mixpanel's Raw Event Export API returns JSONL). Convert locally:

```bash
python3 - <<'EOF'
import json, csv, sys
w = csv.writer(open("events.csv", "w", newline=""))
w.writerow(["user_id", "event", "timestamp"])
for line in open("export.jsonl"):
    r = json.loads(line)
    # Mixpanel: r["event"], r["properties"]["distinct_id"], r["properties"]["time"] (epoch s)
    p = r.get("properties", {})
    w.writerow([p.get("distinct_id"), r.get("event"), p.get("time")])
EOF
```

The scanner accepts epoch seconds or milliseconds as well as ISO 8601.
If a warehouse sync exists (most teams have one), prefer the warehouse.

## Checks after any extract

- Users without any event in the activation window: normal for some, but if above
  ~40% check whether signup and event ids match.
- Duplicate events (same user, event, timestamp to the millisecond): deduplicate in SQL
  with `SELECT DISTINCT` or by `event_id` if the pipeline provides one.
- Time zones: compare signup and event timestamps in UTC. A window shifted by hours
  matters for 1-day windows.
