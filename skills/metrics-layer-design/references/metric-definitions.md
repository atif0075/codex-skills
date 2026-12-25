# Metric definitions, decision records and the catalog

Use in Phase 2 (definitions and conflicts) and Phase 6 (catalog).

## Definition template

Every field is required. "N/A" is allowed only with a reason.

```markdown
### Net revenue

- **Semantic layer name:** `net_revenue`
- **Business question:** How much money did we keep from orders placed in the period?
- **Owner:** Finance (approver: <name>), technical owner: Analytics Engineering
- **Formula in words:** Sum of order amounts minus refunded amounts, for orders not cancelled.
- **Formula in SQL (reference):**
  `sum(amount - coalesce(refund_amount, 0)) filter (where status <> 'cancelled')` over `analytics.fct_orders`
- **Grain of source:** one row per order (`order_id`)
- **Time attribution:** `ordered_at`, reported in Europe/Berlin (company timezone)
- **Currency:** converted to EUR at the daily rate on `ordered_at` (column `amount` is already EUR)
- **Includes:** all channels, B2B and B2C, test orders excluded upstream (`is_test = false` in staging)
- **Excludes:** cancelled orders; taxes; shipping fees
- **Allowed dimensions:** channel, customer region, customer type, product category (via order items: NOT allowed, would fan out)
- **Known caveats:** refunds can land up to 60 days after the order; the last two months restate
- **Related metrics:** gross bookings (`gross_bookings`, includes cancelled, before refunds)
- **Decision records:** DR-003
- **Used in:** Exec weekly dashboard, Board pack revenue page
```

## Decision record template

```markdown
# DR-003: Definition of revenue on executive dashboards

Status: accepted   Date: 2026-11-04   Decider: <finance owner>   Consulted: product analytics, sales ops

## Context
Two dashboards both titled "Revenue" showed different numbers for September 2026.

## Variants found
| Variant | Where | Formula | Sept 2026 value |
|---|---|---|---|
| A | Finance dashboard | sum(amount) excluding cancelled | 1,284,330 |
| B | Product dashboard | sum(amount - refund) including cancelled | 1,190,915 |

## Difference explained
- Cancelled orders: B includes 41,220 that A excludes.
- Refunds: B subtracts 134,635 that A ignores.
Reproduction queries: `metrics-inventory/dr-003/*.sql`

## Decision
"Net revenue" = amount minus refunds, cancelled excluded (neither A nor B exactly).
Variant A survives as "Gross bookings (excl. cancelled)". Variant B is retired.

## Consequences
- Product dashboard numbers drop by ~X% for past months from <effective date>.
- Announcement posted in <channel> on <date>.
```

Values in examples are illustrative; real records use the reproduced numbers.

## Common conflict types and how to settle them

| Conflict | Question to ask the owner |
|---|---|
| Gross vs net (refunds, discounts, tax) | Which number do we steer the business by, and which does finance report externally? |
| Booking vs recognition timing | Is this a sales performance metric (booking date) or a financial one (recognition)? |
| Timezone | Which calendar does the business close its books in? |
| Active user definition (login, any event, key action) | Which action indicates someone got value? |
| Customer vs account vs user | Who pays, and who uses? Usually separate entities and separate metrics. |
| Inclusion of internal/test/free accounts | Exclude upstream, once, in staging; record the rule. |
| Currency conversion rate date | Rate at transaction date or at reporting date? |
| Late-arriving data and restatement | How far back may numbers change, and how is that shown? |

## Naming rules

- Names describe the formula, not the audience: `net_revenue`, not `exec_revenue`.
- Qualifiers in fixed order: `<aggregation>_<entity>_<qualifier>` where needed
  (`active_users_7d`, `new_customers_b2b`).
- Never reuse a retired name for a different formula within two years.
- Units in labels: "Net revenue (EUR)", "Churn rate (% of MRR)".

## Catalog page template

```markdown
# Metrics catalog

Last updated: <date> from <semantic layer repo commit>. Query names are the semantic layer names.

| Metric | Owner | Definition (short) | Default time | Allowed dimensions | Status |
|---|---|---|---|---|---|
| net_revenue | Finance | Amount minus refunds, excl. cancelled | ordered_at, Europe/Berlin | channel, region, customer type | certified |
| gross_bookings | Finance | Amount incl. refunds, excl. cancelled | ordered_at | channel, region | certified |
| active_users_7d | Product | Distinct users with a key action in trailing 7 days | event_at, UTC | platform, plan | draft |

## net_revenue
<full definition block from the template>

## How to query
- BI: <tool> -> <explore/view name>
- SQL / notebooks: `mf query --metrics net_revenue --group-by metric_time__month`
  (or `dbt sl query ...`, or the Cube REST/SQL API)
- Do not recompute these metrics in dashboard SQL. Ask <channel> to add a dimension instead.

## Status meanings
- certified: definition approved, reconciliation passing, safe for external reporting
- draft: implemented, reconciliation or approval pending
- deprecated: kept for history; use <replacement>
```

Generate the table part of the catalog from the semantic layer YAML in CI (metric `name`,
`label`, `description`, and a `meta` block with `owner` and `status` if you add one), so the
catalog cannot drift from the implementation.
