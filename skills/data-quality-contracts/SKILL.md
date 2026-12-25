---
name: data-quality-contracts
description: Introduces data contracts between producing services and the warehouse - picks the first datasets by blast radius, writes versioned contract specs with owners, schema and semantic rules and service levels, enforces them with checks on produced data, freshness and volume monitors in the warehouse, and breaking-change detection that fails the producer's CI before a bad change ships, plus an incident path for when a contract fails. Use when upstream schema changes keep breaking dashboards or pipelines, when someone asks for "data contracts", "schema change protection", "stop the app team from breaking our tables", "freshness and volume alerts", or when a data incident review says the producer had no idea anyone depended on that column.
license: MIT
---

# Data Quality Contracts

Done well means: each in-scope dataset has a contract file in the producer's repository
with a named owner, versioned with semver; the producer's CI fails on a breaking change that
lacks a major version bump and a consumer sign-off; the warehouse runs schema, semantic,
freshness and volume checks derived from the same contract on a schedule; a failed check
pages the producer's on-call with a runbook; and a report shows, with run logs, that each
check fires on a deliberately broken change and stays quiet on a clean one.

## Before you start

| Input | Why |
|---|---|
| The list of incidents caused by upstream changes in the last 6-12 months | Picks the first contracts by real pain, not by guess |
| Producer repos (app services, event emitters, CDC configs) and their CI | Contracts are enforced where changes originate |
| Warehouse access with permission to create a monitoring schema | Freshness, volume and semantic checks run there |
| Orchestrator (Airflow, Dagster, dbt Cloud, cron) | Schedules the warehouse checks |
| Alert destination (PagerDuty, Opsgenie, Slack channel) per producing team | Incident path |
| Names of a producer owner and a consumer owner per dataset | Contracts without owners are documentation |

Hard stops, confirm with the user before:

- Making any producer CI check blocking (`required` status) on a repo you do not own. Start
  in warn mode and get the producing team's agreement first.
- Adding constraints (`NOT NULL`, `CHECK`) to production OLTP tables. That is a schema
  migration with locking implications; hand it to the owning team.
- Paging a team that has not agreed to be on the hook for the contract.

Contracts are an agreement between teams. The engineering here is easy; the agreement is
the work. Expect to draft, then negotiate, then enforce.

## Phase 1 - Discover and pick the first datasets

Checklist:

- [ ] List upstream-caused incidents with: dataset, change that caused it, detection delay, impact.
- [ ] Map lineage from those datasets to consumers (dbt `exposures`, BI lineage, `dbt ls --select source:<src>+`).
- [ ] For each candidate dataset, record producer team, interface type (OLTP table via CDC/ELT, event topic, API extract, file drop), and change frequency (`git log --since=6.months --oneline -- <schema path> | wc -l` in the producer repo).

Score candidates and pick 2-3 to start:

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Incidents in last 6 months | none | 1 | 2+ |
| Downstream consumers | 1 internal model | a few marts | exec dashboards, finance, customer-facing |
| Schema change rate | yearly | quarterly | monthly or more |
| Producer team willing | no | maybe | yes |

Do not start with the dataset whose producer is unwilling; a contract nobody agreed to gets
deleted after the first failing build.

Exit gate: 2-3 datasets chosen, each with a named producer owner and consumer owner who
have agreed to review a draft.

## Phase 2 - Draft the contracts

Read `references/contract-spec.md` before drafting. It defines the bundled format, the
type vocabulary, semantic rule types, service levels and how each maps to producer schemas
(Postgres DDL, Avro, Protobuf, JSON Schema).

Bootstrap the field list from what is actually produced, not from memory:

```sql
-- Warehouse copy of the producer table
select column_name, data_type, is_nullable
from information_schema.columns
where table_schema = 'raw_shop' and table_name = 'orders'
order by ordinal_position;
```

```sql
-- Profile values to propose enums, ranges and nullability (Snowflake/Postgres syntax)
select
  count(*)                                         as n,
  count(*) - count(status)                         as status_nulls,
  count(distinct status)                           as status_distinct,
  min(amount) as amount_min, max(amount) as amount_max,
  sum(case when currency !~ '^[A-Z]{3}$' then 1 else 0 end) as bad_currency
from raw_shop.orders
where updated_at >= current_date - 30;
```

(On Snowflake use `not regexp_like(currency, '^[A-Z]{3}$')`; on BigQuery
`not regexp_contains(currency, r'^[A-Z]{3}$')`.)

Write `contracts/<dataset>.yaml` in the producer repo (or a shared contracts repo if the
producer team prefers). Minimum content: owner, consumers, primary key, every field the
consumers read with type and required flag, enums for status-like fields, ranges for
amounts, at least one semantic rule that captures a past incident, freshness and volume
service levels, and `version: 1.0.0`.

Only put fields in the contract that someone downstream reads. Contracting every column
freezes the producer for no benefit; unlisted columns stay free to change.

Lint it:

```bash
python3 scripts/contract_check.py validate contracts/orders.yaml
```

The script accepts `.json` with the standard library alone; `.yaml` needs PyYAML
(`pip install pyyaml`), which is the only dependency.

Exit gate: each contract passes `validate`, and both owners have approved it in a pull
request (the approval is the agreement; link it in the report).

## Phase 3 - Enforce at the producer: breaking-change detection

The check compares the contract on the PR branch with the one on the main branch:

```bash
git show origin/main:contracts/orders.yaml > /tmp/orders.base.yaml
python3 scripts/contract_check.py diff /tmp/orders.base.yaml contracts/orders.yaml
```

Exit 0 means no breaking change, or a breaking change with a major version bump when
`--allow-major` is passed; exit 1 means breaking without the bump. What counts as breaking
(removed field, type change, required to nullable, new enum value, loosened range, changed
primary key, loosened freshness) is defined in `references/contract-spec.md`.

Wire it into the producer's CI. GitHub Actions:

```yaml
name: data-contract
on:
  pull_request:
    paths: ["contracts/**", "db/migrations/**", "schemas/**"]
jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - run: pip install pyyaml
      - name: Breaking change check
        run: |
          for f in $(git diff --name-only origin/${{ github.base_ref }}...HEAD -- contracts/); do
            if git cat-file -e origin/${{ github.base_ref }}:"$f" 2>/dev/null; then
              git show origin/${{ github.base_ref }}:"$f" > /tmp/base.yaml
              python3 path/to/contract_check.py diff /tmp/base.yaml "$f" --allow-major
            fi
          done
```

Contract files only help if they change when the schema changes. Tie them together:

- If the producer has a typed schema (Avro, Protobuf, JSON Schema), check that schema
  too. Protobuf: `buf breaking --against '.git#branch=main'`. Avro with Confluent Schema
  Registry: set the subject's compatibility to `BACKWARD` or `FULL` and test before
  registering: `curl -s -X POST -H "Content-Type: application/vnd.schemaregistry.v1+json" --data @payload.json "$SR_URL/compatibility/subjects/orders-value/versions/latest"`.
- If the dataset is an OLTP table replicated by CDC or ELT, add a CI step that fails when
  a migration touches a contracted table but the PR does not touch its contract. A grep
  over the migration diff for the table name is crude and effective:

```bash
changed=$(git diff --name-only origin/main...HEAD -- db/migrations/)
if [ -n "$changed" ] && git diff origin/main...HEAD -- $changed | grep -qiE '\b(alter|drop|rename)\b.*\borders\b'; then
  git diff --name-only origin/main...HEAD | grep -q '^contracts/orders.yaml$' \
    || { echo "Migration touches orders but contracts/orders.yaml did not change"; exit 1; }
fi
```

- Producer-side unit test: serialize a real event or row from the producer's test suite
  and run `contract_check.py check-sample` on it, so a code change that starts emitting
  `null` for a required field fails in CI.

Start every check in warn mode (`|| true` and a PR comment) for two weeks, review what it
flags with the producer, then make it a required status check.

Exit gate: a throwaway PR that removes a contracted field fails the check, and one that
adds an optional field passes. Save both CI run links.

## Phase 4 - Enforce in the warehouse: schema, semantic, freshness, volume

Producer CI catches intentional changes. Warehouse checks catch everything else: bugs,
backfills, partial loads, a stalled connector.

Read `references/monitors-and-incidents.md` for the SQL patterns per warehouse and the
alert routing. Implement four check types per contract:

| Check | Fires when | Typical schedule |
|---|---|---|
| Schema | A contracted column is missing or its type differs | Every load, or hourly |
| Semantic | Rule violations above the contract's tolerance (enum, range, cross-field) | Every load |
| Freshness | `max(timestamp_field)` older than `max_delay_minutes` | Every 15 minutes |
| Volume | Rows in the last period outside `min_rows` or `max_change_pct` vs the trailing median | Daily or hourly |

If the team uses dbt, express them as source tests and source freshness so they run in
the existing job:

```yaml
sources:
  - name: shop
    schema: raw_shop
    loaded_at_field: _loaded_at
    freshness:
      warn_after: {count: 30, period: minute}
      error_after: {count: 60, period: minute}
    tables:
      - name: orders
        meta:
          contract: contracts/orders.yaml
          owner: "@checkout-team"
        columns:
          - name: order_id
            data_tests: [unique, not_null]
          - name: status
            data_tests:
              - accepted_values:
                  arguments:
                    values: [placed, paid, shipped, cancelled, refunded]
```

(dbt 1.10 moved generic test arguments under `arguments:`; on earlier versions put
`values:` directly under `accepted_values:`. Freshness is configured under `config:` on
newest versions; follow what `dbt parse` accepts without deprecation warnings.)

```bash
dbt source freshness --select source:shop
dbt test --select source:shop
```

Without dbt, run the bundled sample checker against a recent extract, scheduled by the
orchestrator:

```bash
# Export the last load window to CSV or JSONL with the warehouse CLI, then:
python3 scripts/contract_check.py check-sample contracts/orders.yaml extract.jsonl --max-report 20
```

Exit gate: each check type has fired at least once in a controlled test (insert a bad row
into a dev copy, pause a dev load, truncate a dev partition) and the alert reached the
right channel. Save the alert links or screenshots.

## Phase 5 - Incident path

A failed contract is an incident with an owner, not a red cell in a dashboard nobody
opens. Using `references/monitors-and-incidents.md`, set up:

1. Routing: each contract's `owner.alert` goes to the producer's on-call. The consumer
   owner is notified, not paged.
2. A runbook per contract (template in the reference): how to confirm, how to stop the
   bleed (pause downstream models with a dbt selector exclusion or a circuit-breaker flag),
   how to backfill, who decides whether to roll back the producer change.
3. Circuit breaker: downstream marts do not build on top of a failed contract. In dbt,
   run `dbt build --select source:shop+` so failing source tests skip children; outside
   dbt, have the orchestrator check the latest check status before running the
   downstream task.
4. Post-incident: every contract failure ends with either a contract change (the rule was
   wrong) or a producer fix, recorded in the contract's changelog.

Exit gate: one tabletop run-through with both owners using a past incident, and the
runbook updated from what came up.

## Phase 6 - Verify

- [ ] For each contract: `validate` passes; CI breaking-change check has one failing and one passing PR on record.
- [ ] Warehouse checks: each of schema, semantic, freshness, volume has one controlled firing and one clean run on record.
- [ ] Alerts route to the producer on-call and the runbook link is in the alert body.
- [ ] Downstream builds skip on a failed contract (show the orchestrator log).
- [ ] Measure baseline false-positive rate over at least one week of clean runs: count alerts that required no action. Tune tolerances in the contract (with a version bump if loosening), not in the check code.

## Phase 7 - Proof: fill the report

Fill `templates/report.md` with: contracts and their approvals, CI evidence links
(failing and passing), warehouse check firing evidence, alert routing evidence, a week of
check results with false-positive count, and the before baseline from Phase 1 (incident
count and detection delay). Do not claim a reduction in incidents until there is a
comparable period of data; until then state "baseline recorded, effect not yet measurable".

## Pitfalls

- Writing contracts for everything at once. Three enforced contracts beat thirty draft ones.
- Contracting every column. Only fields consumers read belong in the contract.
- Making the CI check blocking on day one. Producers will bypass or remove it; earn trust
  in warn mode first.
- Treating a new enum value as safe. Consumers with `case` mappings silently drop the new
  value into "other" or null.
- Volume checks with fixed thresholds on seasonal data; use trailing same-weekday medians.
- Freshness on `_loaded_at` only: a connector can keep loading stale rows. Check a business
  timestamp too when the contract allows.
- Contract files that drift from the real schema because nothing ties migrations to them.
- Paging consumers instead of producers; the people who can fix it need the alert.

Hand off: consumer-side test design to `$data-quality-checks`; pipeline test harnesses to
`$data-pipeline-testing`; API-level consumer-driven contracts (Pact) to `$contract-testing`;
Kafka topic and schema registry setup to `$kafka-streaming`.
