# Layout, chart choices, freshness indicators and the weekly review

## Layout principles

- One screen at 1440x900 without scrolling for tier 1. Drill-downs live on linked pages.
- Reading order follows the KPI tree: north star top-left, drivers to the right and below.
- Same period on every tile (selectable: last complete week / month / quarter).
- Units in every label. Large numbers abbreviated consistently (1.2M, not 1,204,331.27).
- Definitions one click away (info icon or collapsed section), not in a separate wiki only.

## KPI tile anatomy

```
+-------------------------------------+
| Net new ARR             (i)  owner  |
| $412K            ▼ 8.4% vs prior wk |
| Plan $450K       AT RISK (-8.4%)    |
| ▁▂▃▅▄▆▅▇▆▅▆▅▄  13 weeks              |
| Data as of Mon 06:10 (fresh)        |
+-------------------------------------+
```

- Value: last complete period.
- Delta vs prior period: arrow and %; color by `direction` (up-good vs down-good), not by sign.
- Status vs plan/target: text label plus color.
- Sparkline: 13 periods, no axes, last point highlighted.
- Freshness line only when stale, or always in small grey text; never hide it.

## Chart choices

| Question | Chart | Avoid |
|---|---|---|
| Is the north star on plan over time? | Line with plan line (dashed), 52 periods | Bar charts for long time series |
| What moved the parent this period? | Waterfall (bridge) from prior to current via drivers | Pie charts |
| Composition over time (ARR by segment) | Stacked area or 100% stacked bars if share matters | 3D anything |
| Compare segments now | Sorted horizontal bars | Unsorted vertical bars with rotated labels |
| Funnel conversion | Bar per stage with conversion % between | Funnel shapes that distort area |
| Distribution (deal sizes, cycle times) | Histogram or box plot | Averages only |
| Many small trends (regions, teams) | Small multiples with shared y-axis | One spaghetti line chart |
| Single number with target | Tile with bullet bar | Gauges and speedometers |

Rate metrics with small denominators (weekly win rate on 30 deals) get a trailing 4-week
window or confidence band so noise is not read as signal.

## Freshness indicators

Implementation pattern, independent of BI tool:

1. The generated `_freshness.sql` returns `source_table, last_loaded_at, hours_behind, max_delay_hours, stale`.
2. Header badge: "Data as of <min(last_loaded_at) across tier-1 sources>", red when any
   tier-1 source is stale.
3. Tile marker: join each KPI to its sources (from the spec) and show "Stale since ..." on
   tiles whose sources are stale.
4. Alert: the orchestrator runs the freshness query 2 hours before the weekly meeting and
   posts to the data team channel if anything is stale, so it is fixed or explained before
   leaders see it.

Freshness by event time vs load time: `_loaded_at` shows the pipeline ran; the max event
timestamp shows data actually arrived. When both are available, use load time for the
badge and add an event-time check on the north-star source.

## Tool notes

| Tool | Tile with target status | Freshness badge | Usage logs |
|---|---|---|---|
| Looker | Single Value viz with comparison field; table calcs for status | Dashboard tile from freshness explore; LookML `datagroup` for caching | System Activity |
| Tableau | KPI sheet with calculated status field; sparkline via separate sheet | Sheet from freshness query in header | Admin Insights |
| Power BI | Card / KPI visual with target measure; DAX measure for status | Card bound to freshness table | Activity log, usage metrics |
| Metabase | Number / Trend visualization with goal line | Question from freshness SQL pinned top | Usage analytics (paid) / `view_log` |
| Superset | Big Number with Trendline; conditional formatting in table | Big Number chart from freshness dataset | `logs` table |

## Weekly review: meeting template

```markdown
# Weekly business review - <date>

Chair: <sponsor>   Data as of: <freshness badge value>   Dashboard: <link>

## 1. Actions from last week (5 min)
| Action | Owner | Due | Status |
|---|---|---|---|

## 2. Off track and at risk (15 min)
<pre-filled by kpi_tree.py review; owners add explanation and action before the meeting>

| KPI | Value | vs prior | vs plan | Status | Owner | Explanation | Action | Due |
|---|---|---|---|---|---|---|---|---|

## 3. On track (2 min, no discussion unless asked)
<pre-filled list>

## 4. Data issues (3 min)
- Stale sources, definition questions, requested changes (go to the spec PR, not the dashboard)

## 5. Decisions made (5 min)
| Decision | Owner | Recorded in |
|---|---|---|
```

Rules that keep the ritual alive:

- The meeting starts from the dashboard, not slides.
- Owners write explanations before the meeting; the meeting is for decisions.
- On-track KPIs get no airtime unless someone asks.
- A KPI that is never discussed for a quarter is a candidate for tier 2.
- Changes to definitions and targets are proposed in the meeting and made through the spec,
  with a note in the next review doc.

## Adoption queries

Superset example (metadata database):

```sql
select date_trunc('week', dttm) as week, count(distinct user_id) as viewers, count(*) as views
from logs
where action = 'log' and dashboard_id = <id>
group by 1 order by 1;
```

Metabase example (application database, open-source edition):

```sql
select date_trunc('week', timestamp) as week, count(distinct user_id) as viewers, count(*) as views
from view_log
where model = 'dashboard' and model_id = <id>
group by 1 order by 1;
```

(Check the column names against your Metabase version; the application schema changes
between releases.)

Compare viewers with the intended audience list; report the share of the audience that
opened the dashboard in the 24 hours before each review meeting.
