---
name: executive-kpi-dashboard
description: Builds a leadership dashboard that gets used - turns company goals into a KPI tree, writes a definition and owner for every KPI, implements tested SQL per metric, lays out one screen with deliberate chart choices, shows data freshness on every tile, and installs a weekly review ritual with a pre-filled agenda, then measures whether leaders actually open it. Use when leadership asks for "a KPI dashboard", "a company scorecard", "an exec dashboard", "board metrics in one place", when the current exec dashboard has 40 charts nobody trusts, or when weekly business reviews run on screenshots and spreadsheets.
license: MIT
---

# Executive KPI Dashboard

Done well means: every number on the dashboard traces to a company goal through a KPI tree;
each KPI has a written definition, an owner, a target and a SQL query with tests; the
dashboard fits on one screen and each tile shows value, change, target status and data
freshness; a weekly review uses the dashboard as its agenda; and usage logs show leaders
opening it in the weeks after launch. The report proves this with the spec, test results,
screenshots and usage counts, not with opinions about the design.

## Before you start

| Input | Why |
|---|---|
| Company goals for this year/quarter (OKRs, strategy memo, board deck) | KPIs must ladder to them |
| Who the audience is (CEO staff, board, department heads) and when they meet | Shapes cadence, depth, layout |
| BI tool in use (Looker, Tableau, Power BI, Metabase, Superset, Hex, Mode) and admin access | Build target and usage logs |
| Warehouse access and the existing marts or semantic layer | KPI SQL builds on these |
| Current exec reporting artifacts (dashboards, spreadsheets, decks) | Inventory and what to retire |
| An executive sponsor who will run the weekly review | Without one the ritual dies |

Hard stops, confirm before:

- Publishing a number that differs from what finance reports externally (revenue, ARR,
  bookings). Finance signs off on those definitions first.
- Showing people-level data (individual sales reps, employee metrics) to a wide audience.
- Retiring or redirecting an existing exec dashboard; announce and keep it read-only for
  one cycle.

## Phase 1 - Goals and audience

Interview the sponsor (or read the strategy documents) and write down:

- [ ] The 3-5 company goals for the period, in the leadership's own words.
- [ ] For each goal, "how will we know we are winning" in one sentence.
- [ ] The decisions this dashboard should inform in the weekly meeting (hiring pace,
      spend, roadmap priority, pipeline coverage).
- [ ] Cadence: weekly review, monthly board update, or both. Data granularity follows.
- [ ] What leaders look at today and why they stopped trusting it (if they did).

Exit gate: the sponsor confirms the goal list and decision list in writing (a comment on the
doc or PR is enough).

## Phase 2 - Build the KPI tree

Read `references/kpi-tree-and-definitions.md` before drafting. A KPI tree has one
north-star (or one per goal) at the top, driver metrics that explain movement in it, and
input metrics teams can act on directly. Example for a B2B SaaS goal "grow efficiently":

```
Net new ARR (north star for "grow")
├── New business ARR = new deals x average deal size
│   ├── Qualified pipeline created (input: marketing, SDR)
│   └── Win rate (input: sales)
├── Expansion ARR
└── Churned + contracted ARR (input: customer success)
Burn multiple (north star for "efficiently") = net burn / net new ARR
```

Rules:

- Tier 1 (on the main screen): 6-10 KPIs maximum. Everything else is tier 2 (drill-down).
- Every tier-1 KPI has a parent goal; delete any that does not.
- Prefer rates and ratios that leaders can act on over vanity totals (cumulative signups).
- Pair metrics that can be gamed with a counter-metric (growth with retention, speed with
  quality).

Write the tree into `kpi/spec.json` (format in the reference; YAML also works if PyYAML is
installed) and validate it:

```bash
python3 scripts/kpi_tree.py validate kpi/spec.json
python3 scripts/kpi_tree.py tree kpi/spec.json
```

`validate` fails if a KPI lacks an owner, definition, unit, direction, target, cadence, a SQL
file that exists, or a freshness rule for its source tables, or if the tree has orphans or
cycles. Run `python3 scripts/kpi_tree.py --help` for all subcommands.

Exit gate: the sponsor approves the tree and tier-1 list.

## Phase 3 - Definitions and owners

For each KPI fill the definition block (template in the reference): question answered,
formula in words, grain, time attribution and timezone, inclusions/exclusions, owner,
target and its source (plan, OKR, board), and caveats. Owners are people who can explain
a movement in the weekly meeting, not the analyst who wrote the SQL.

If the company has conflicting versions of a KPI, resolve them before building (the
`metrics-layer-design` skill covers this end to end; `$saas-metrics` and
`$product-metrics` cover standard formulas).

Exit gate: each tier-1 owner has approved their definition and target.

## Phase 4 - SQL per KPI, with tests

One file per KPI under `kpi/sql/`, returning a fixed shape so the dashboard, tests and
review script can all consume it:

```sql
-- kpi/sql/net_new_arr.sql
-- Returns one row per week: period_start, value. Week starts Monday, company timezone.
with movements as (
    select date_trunc('week', convert_timezone('UTC', 'America/New_York', effective_at)) as period_start,
           sum(case when movement_type in ('new', 'expansion', 'reactivation') then arr_delta else 0 end)
         + sum(case when movement_type in ('contraction', 'churn') then arr_delta else 0 end) as value
    from analytics.fct_arr_movements
    where effective_at >= dateadd(week, -60, current_date())
    group by 1
)
select period_start, value from movements order by period_start;
```

If a semantic layer exists, query it instead of writing raw SQL (for example
`mf query --metrics net_new_arr --group-by metric_time__week`), and record that in the spec.

Tests for each KPI query (run in CI or the orchestrator):

| Test | SQL pattern |
|---|---|
| No missing periods | Generate the expected week series and left join; zero nulls |
| No duplicate periods | `select period_start from (...) group by 1 having count(*) > 1` returns zero rows |
| Value within sane bounds | `value between <min> and <max>` from the spec, catches unit errors (cents vs dollars) |
| Matches finance for closed periods (finance KPIs) | Compare last closed month to the finance-reported figure within tolerance |
| Week-over-week jump guard (warn) | `abs(value / lag(value) - 1) > 0.5` flags for a human look before the meeting |

If the KPIs live in dbt, make each query a model (`kpi_net_new_arr`) and express these as
dbt tests (`unique` on `period_start`, `dbt_utils.accepted_range` or `dbt_utils.expression_is_true`
on `value`); `$dbt-testing` has patterns.

Exit gate: all KPI queries run, all tests pass on current data, finance-owned KPIs match
the finance figure for the last closed period.

## Phase 5 - Layout and chart choices

Read `references/layout-and-review.md` for the layout grid, chart selection table and
freshness indicator patterns. The core layout:

```
+--------------------------------------------------------------------------+
| Title, period selector, "Data as of <oldest source freshness>" badge     |
+-----------+-----------+-----------+-----------+-----------+--------------+
| KPI tile  | KPI tile  | KPI tile  | KPI tile  | KPI tile  | KPI tile     |  <- tier 1, ordered by tree
| value     | value     | ...                                              |
| vs prior  | vs target | sparkline (13 weeks)                             |
+-----------+-----------+-----------+-----------+-----------+--------------+
| North-star trend vs target/plan line (52 weeks)  | Driver decomposition  |
+--------------------------------------------------+-----------------------+
| Driver trends (small multiples, shared x-axis)                           |
+--------------------------------------------------------------------------+
| Definitions and owners (collapsed), last refresh per source              |
+--------------------------------------------------------------------------+
```

Each tile shows: current value with unit, change vs prior period (absolute and %), status vs
target (on track / at risk / off track as text plus color, never color alone), a 13-period
sparkline, and a freshness marker if its source is stale.

Hand off detailed visual polish to `$dashboard-design` or `$data-visualization-design` if
needed; tool-specific build steps to `$bi-dashboards` or `$grafana-dashboards`.

## Phase 6 - Build and wire freshness

Build the dashboard in the user's BI tool from the KPI queries. Generate the freshness
query from the spec so every source table in the tree is covered:

```bash
python3 scripts/kpi_tree.py freshness-sql kpi/spec.json --dialect snowflake > kpi/sql/_freshness.sql
```

It returns one row per source table with the last load time, hours behind and a
`stale` flag against each table's `max_delay_hours`. Use it for the header badge (oldest
source) and per-tile markers (a KPI is stale if any of its sources is). Schedule an alert
to the data team when a tier-1 source is stale before the weekly meeting.

Checklist before launch:

- [ ] Every tile's number matches its KPI query output for the latest period.
- [ ] Status colors match the review script's statuses for the same data.
- [ ] Freshness badge turns stale when you point it at a deliberately old table (test it).
- [ ] Loads in under ~10 seconds (cache or pre-aggregate if not).
- [ ] Readable on a laptop screen and in a screen-share at 1080p.
- [ ] Access restricted to the intended audience.

## Phase 7 - Weekly review ritual

The dashboard earns its place in a meeting. Set up with the sponsor:

1. Fixed slot (for example Monday 30 minutes), sponsor chairs.
2. Before the meeting, generate the pre-filled review doc from the latest values:

```bash
# values.csv: kpi_id,period,value[,plan] exported from the KPI queries
python3 scripts/kpi_tree.py review kpi/spec.json kpi/values.csv > reviews/2026-11-02.md
```

   It lists each tier-1 KPI with value, change vs prior period, status vs plan or target,
   and owner, with off-track and at-risk KPIs first, followed by a blank "explanation /
   action / owner / due" table.
3. Owners of off-track or at-risk KPIs come with a one-line explanation and an action.
4. Actions are reviewed at the start of the next meeting.
5. Definition or target changes go through the spec PR, never through editing a tile.

The full meeting template is in `references/layout-and-review.md`.

## Phase 8 - Measure adoption

After 4 weeks, pull usage from the BI tool's logs:

| Tool | Where usage lives |
|---|---|
| Looker | System Activity: History explore (dashboard views by user and day) |
| Tableau Cloud/Server | Admin Insights / `views_stats` in the repository |
| Power BI | Activity log (Admin API `activityevents`) or usage metrics report |
| Metabase | Usage analytics (Pro/Enterprise) or the `view_log` table in the application database |
| Superset | `logs` table in the metadata database (action, dashboard_id, user_id) |

Report weekly distinct viewers from the intended audience, views in the 24 hours before each
review meeting, and which tiles are never drilled into (candidates to remove).

## Phase 9 - Proof: fill the report

Fill `templates/report.md` with: goals and decisions confirmed, the KPI tree and validation
output, definitions with owner approvals, SQL test results, finance reconciliation for
closed periods, screenshots of the dashboard and the freshness test, the first review doc
generated, and adoption numbers from usage logs. If adoption is low, say so and list the
causes found; do not describe the dashboard as "used" without the log numbers.

## Pitfalls

- Starting with charts instead of goals. The result is a wall of metrics nobody owns.
- Too many tier-1 KPIs. Past about ten, leaders stop reading and start scanning for red.
- Colors without text for status; inaccessible for color-blind viewers and unclear on
  projectors.
- Comparing a partial current week with full prior weeks; show the last complete period by
  default, with the in-progress period labeled.
- Targets without a time path. "1,200 by December" needs a monthly plan line to judge
  status in October.
- No freshness indicator: one stale source and leaders lose trust in every tile.
- Dashboard numbers that differ from finance's for the same name. Rename or reconcile.
- Skipping the ritual. A dashboard without a meeting that uses it decays within a quarter.
- Mixing grains on one screen (weekly tiles next to a month-to-date chart) without labels;
  leaders compare numbers that were never comparable.
- Building tiles directly on raw or staging tables. When the source schema changes, the exec
  dashboard is the first thing to break; build on tested marts or the semantic layer.
- Letting tile-level filters silently diverge from the KPI SQL (a BI filter excluding a
  region). Every tile must equal its query output; check after every edit.
