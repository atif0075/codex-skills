---
name: data-quality-checks
description: Designs data validation gates for pipelines with Great Expectations (GX Core 1.x), Soda checks (SodaCL), dbt tests and plain SQL - schema, volume, freshness, completeness, uniqueness, validity, referential and reconciliation checks, blocking versus warning severity, quarantine tables and write-audit-publish. Use when the user wants to stop bad data reaching dashboards or downstream tables, add checks to an ingestion or ETL job, choose between Great Expectations, Soda and dbt tests, profile a new dataset to set thresholds, or investigate why a data incident slipped through.
license: MIT
---

# Data quality checks

Done well means: every published dataset passes a small set of checks tied to real failure
modes before consumers can see it, failures block or warn according to an agreed severity,
bad rows are quarantined with a reason instead of silently dropped, and each check's
threshold came from profiling, not guessing.

## Before adding checks

1. Read `AGENTS.md` and find what already exists: dbt tests (`data_tests:` in YAML),
   `great_expectations/` or `gx/` folders, `checks*.yml` (Soda), assertion helpers in jobs.
   Extend the existing tool instead of adding a second one.
2. List the consumers and what hurts them: a finance dashboard needs reconciliation, an ML
   feature table needs distribution checks, an API export needs schema stability.
3. Profile the data to set thresholds. For a CSV, run the bundled profiler:

```bash
python3 scripts/profile_csv.py data/orders.csv --key order_id --not-null order_id,amount \
    --max-null-rate email=0.05 --min-rows 1000
```

   It streams the file, prints null rate, distinct count and inferred type per column, flags
   mixed types and ragged rows, and exits 1 when a rule fails (0 on pass, 2 on read errors),
   so it also works as a quick CI gate. For warehouse tables, run the equivalent SQL
   (`count(*)`, `count_if(col is null)`, `count(distinct col)`, min, max) per column.

## Check catalogue

| Category | Example rule | Typical severity |
|---|---|---|
| Schema | Expected columns and types present; no unexpected columns in contracts | Block |
| Volume | Row count > 0; within +/-30% of the trailing 7-day median | Block on zero, warn on drift |
| Freshness | `max(loaded_at)` within the SLA (e.g. < 6 h) | Warn, block for SLA-bound marts |
| Completeness | Key and required fields not null; optional fields under a measured null rate | Block for keys |
| Uniqueness | Primary or grain key unique | Block |
| Validity | Enum values, ranges (`amount >= 0`), regex for formats | Warn or quarantine rows |
| Referential | Every `customer_id` exists in customers | Warn (late-arriving dims) |
| Reconciliation | Sum of amount equals source system total for the day | Block for finance |
| Distribution | Mean or null rate within historical bounds | Warn |

Start with schema, volume, freshness, key uniqueness and not-null. Add the rest where an
incident or a consumer requirement justifies it. Ten meaningful checks beat two hundred noisy ones.

## Where gates go

```
source -> [ingest gate: schema, volume, parse errors]
       -> staging -> [transform gate: keys, validity, referential]
       -> publish candidate -> [publish gate: reconciliation, freshness] -> swap/expose
```

Write-audit-publish: build into a staging table or branch, run the gate, and only then swap
or merge into the published table. On failure, the previous good version stays visible.

## Tool choice

| Situation | Use |
|---|---|
| Transformations live in dbt | dbt data tests and contracts (see `$dbt-testing`) |
| Python pipelines, DataFrames, or many file-based sources | Great Expectations (GX Core 1.x) |
| SQL warehouses, YAML-defined checks owned by analysts | Soda (SodaCL) |
| Single job, few rules, no new dependency wanted | Plain assertions or SQL in the job |

## Great Expectations (GX Core 1.x)

```python
import great_expectations as gx
import great_expectations.expectations as gxe

context = gx.get_context()                        # file-backed if a gx/ project exists
source = context.data_sources.add_pandas("pandas")
asset = source.add_dataframe_asset(name="orders")
batch_def = asset.add_batch_definition_whole_dataframe("orders_batch")

suite = context.suites.add(gx.ExpectationSuite(name="orders_publish_gate"))
suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column="order_id"))
suite.add_expectation(gxe.ExpectColumnValuesToBeUnique(column="order_id"))
suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(column="amount", min_value=0))
suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(
    column="status", value_set=["placed", "shipped", "delivered", "returned"], mostly=0.99))
suite.add_expectation(gxe.ExpectTableRowCountToBeBetween(min_value=1000))

batch = batch_def.get_batch(batch_parameters={"dataframe": df})
result = batch.validate(suite)
if not result.success:
    failed = [r.expectation_config.type for r in result.results if not r.success]
    raise RuntimeError(f"orders gate failed: {failed}")
```

The 0.x API (`get_validator`, `context.sources`, `ge.from_pandas`) is gone in 1.x; port old
code instead of mixing styles. For scheduled runs, wrap suite and batch in a
`ValidationDefinition` and a `Checkpoint` with notification actions.

## Soda (SodaCL)

```yaml
# checks/orders.yml
checks for orders:
  - row_count > 0
  - missing_count(order_id) = 0
  - duplicate_count(order_id) = 0
  - invalid_count(status) = 0:
      valid values: [placed, shipped, delivered, returned]
  - freshness(loaded_at) < 6h
  - min(amount) >= 0
  - schema:
      fail:
        when required column missing: [order_id, customer_id, amount]
```

```bash
soda scan -d warehouse -c soda/configuration.yml checks/orders.yml   # needs DB network access
```

This is Soda Core 3.x syntax. Soda 4 moved to a data-contract YAML format; check the installed
version (`soda --version`) and match the project's existing files.

## Plain SQL gate

```sql
-- returns rows only when something is wrong; the job fails if any row comes back
select 'duplicate order_id' as problem, count(*) as n
from (select order_id from staging.orders group by 1 having count(*) > 1) d
having count(*) > 0
union all
select 'negative amount', count(*) from staging.orders where amount < 0 having count(*) > 0
union all
select 'no rows', 0 where not exists (select 1 from staging.orders);
```

## Quarantine instead of dropping

Rows that fail row-level validity go to `<table>_rejects` with `reason`, `check_name`,
`run_id` and the raw payload. The job reports the reject count and fails if it exceeds a
threshold (for example 0.5% of rows). Never filter bad rows away without recording them.

## Gotchas

- Checks that always warn train people to ignore alerts. Fix or delete them.
- Static volume thresholds break on weekends and holidays; compare to the same weekday or a
  trailing median.
- `unique` checks on large tables are expensive; scope to the new partition.
- Freshness on `updated_at` measures source activity, not pipeline health; use a load
  timestamp the pipeline writes.
- A check that runs after the table is already published only tells you about the incident.
  Gate before publish.
- New tools (GX, Soda) need package installs and network; get approval in the sandbox and add
  them to the project's dependency file.

## Verification

- Seed a known-bad fixture (duplicate key, null in a required column, negative amount) and
  confirm each gate fails with a clear message, then passes on clean data.
- Run the gate against the last 7 days of real data to measure false positive rate before
  making it blocking.

## Report template

```markdown
**Dataset:** analytics.orders (daily, consumers: finance dashboard, churn model)
**Gates:** ingest (schema, volume), publish (key unique, not-null x3, status set 99%, reconciliation vs billing)
**Tooling:** Soda 3.x checks in checks/orders.yml, run after dbt build in the orchestrator
**Severity:** block on schema/key/reconciliation; warn on freshness > 6 h and referential
**Backtest:** 7 days of history, 0 false blocks, 2 warns (late customer dimension)
**Quarantine:** orders_rejects with reason; job fails above 0.5% rejects
```
