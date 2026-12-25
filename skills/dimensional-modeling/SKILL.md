---
name: dimensional-modeling
description: Designs Kimball-style star schemas for analytics warehouses - declares the grain, separates facts from dimensions, chooses transaction, periodic snapshot or accumulating snapshot facts, assigns surrogate keys and handles slowly changing dimensions (SCD type 1, 2 and 6). Use when modelling a new subject area in Snowflake, BigQuery, Redshift, Databricks or DuckDB, reviewing a dbt mart layer, fixing double-counted metrics from fan-out joins, or deciding how to track history on a customer or product dimension.
license: MIT
---

# Dimensional modeling

A good star schema lets an analyst answer a business question with one fact table, a few
dimension joins and a GROUP BY, and get the same number every time. Every fact table has
exactly one declared grain, every dimension join is many-to-one, and history behaves the
way the business expects when an attribute changes.

## Before designing anything

1. Read `AGENTS.md` and the existing warehouse layout (`models/`, `marts/`, schema
   naming). Match the project's prefixes (`fct_`, `dim_`, `f_`, `d_`) and key naming.
2. List the business process being modelled (orders placed, invoices paid, tickets
   resolved), not the source tables. One process usually means one fact table.
3. Collect 5-10 real questions the model must answer ("revenue by region by week",
   "average days from signup to first order"). Every design choice is tested against them.
4. Profile the sources: row counts, candidate keys, null rates, how often attributes change.
   Uniqueness assumptions you have not tested are the main source of fan-out bugs.

## The four-step design

```
- [ ] 1. Business process: one sentence, e.g. "a line item is added to a placed order"
- [ ] 2. Grain: what one row means, stated in business terms
- [ ] 3. Dimensions: who, what, where, when, how, true at that grain
- [ ] 4. Facts: numeric measures true at that grain, with additivity noted
- [ ] 5. Bus matrix row: which conformed dimensions this fact shares with others
```

Declare the grain before naming any column. "One row per order line per shipment" and
"one row per order" are different tables; mixing them in one table is the classic error.

### Choose the fact table type

| Question shape | Fact type | Grain example | Notes |
|---|---|---|---|
| What happened, how much | Transaction | one row per order line | Most common; insert-only; fully additive measures |
| What was the level at period end | Periodic snapshot | one row per account per day | Balances, inventory; semi-additive (never sum across time) |
| How long did each stage take | Accumulating snapshot | one row per order, updated as milestones land | Multiple date keys; rows are updated in place |
| Did an event occur (no measure) | Factless | one row per student per class attended | Count rows; pair with a coverage table for "did not happen" |

### Measure additivity

| Kind | Example | Rule |
|---|---|---|
| Additive | quantity, extended amount | Sum across every dimension |
| Semi-additive | account balance, stock on hand | Sum across accounts, never across dates; use the period-end value or average |
| Non-additive | unit price, margin %, ratios | Store the numerator and denominator; compute the ratio after aggregating |

Never store a pre-computed percentage as the only measure. `sum(margin_pct)` is wrong
at every level above the grain.

## Dimensions

- **Surrogate keys.** Give every dimension a warehouse-owned key (integer sequence or a
  deterministic hash of natural key plus validity start). Keep the natural key as a column.
  Facts reference the surrogate key, which is what lets SCD type 2 work.
- **Unknown members.** Insert a row with key `-1` (or the hash of `'unknown'`) labelled
  "Unknown" and point unmatched fact rows at it. Never leave a fact foreign key null:
  inner joins silently drop those rows from every report.
- **Date dimension.** Generate one row per calendar day covering the full history plus
  future years. Include fiscal periods, ISO week, holiday flags. Use a smart key
  `20250314` only for the date dimension.
- **Denormalise.** Flatten hierarchies (product -> subcategory -> category) into one
  dimension. Snowflaking saves little storage and costs every query a join.
- **Junk dimension.** Combine low-cardinality flags (is_gift, payment_type, channel) into
  one small dimension instead of five tiny ones or leaving them on the fact.
- **Degenerate dimension.** Order number or invoice number lives on the fact as a plain
  column; it has no attributes worth a table.
- **Role-playing.** One date dimension joined as `order_date_key`, `ship_date_key`,
  `delivery_date_key`; expose views or aliases with role-specific column names.

## Slowly changing dimensions

| Business wants | Type | Mechanism |
|---|---|---|
| Correct the value everywhere, history irrelevant (typo fix, email) | 1 | Overwrite in place |
| Report each fact under the value true at the time (sales region, customer tier) | 2 | New row per change with `valid_from`, `valid_to`, `is_current` |
| Both "as was" and "as is" in the same query | 6 (1+2+3) | Type 2 rows plus a `current_<attr>` column overwritten on all rows |
| Rapidly changing attribute (credit score band changing monthly) | Mini-dimension | Split the volatile attributes into their own dimension keyed from the fact |

Decide per attribute, not per table: a customer dimension commonly has type 1 email and
type 2 segment. Ask the business owner which history they expect; do not guess.

For SCD type 2 SQL (merge pattern, dbt snapshots, point-in-time fact lookup) and the
late-arriving dimension pattern, read [references/scd-patterns.md](references/scd-patterns.md)
when you are implementing history tracking.

## Conformed dimensions and the bus matrix

Facts from different processes can be compared only through dimensions they share with
identical keys and attribute values. Keep a bus matrix in the repo docs:

```markdown
| Fact \ Dimension    | date | customer | product | store | promotion |
|---------------------|------|----------|---------|-------|-----------|
| fct_order_lines     |  x   |    x     |    x    |   x   |     x     |
| fct_returns         |  x   |    x     |    x    |   x   |           |
| fct_inventory_daily |  x   |          |    x    |   x   |           |
```

Never build a second `dim_customer` for one mart. Extend the shared one or create a
shrunken dimension (a strict subset of columns and rows, e.g. `dim_month` from `dim_date`).

## Example: order lines star

```sql
create table fct_order_lines (
    order_line_key     bigint       not null,  -- surrogate for the fact row
    order_date_key     int          not null references dim_date (date_key),
    ship_date_key      int          not null references dim_date (date_key),  -- -1 until shipped
    customer_key       bigint       not null references dim_customer (customer_key),
    product_key        bigint       not null references dim_product (product_key),
    store_key          bigint       not null references dim_store (store_key),
    order_number       varchar(32)  not null,  -- degenerate dimension
    quantity           int          not null,
    gross_amount       numeric(18,2) not null,
    discount_amount    numeric(18,2) not null,
    net_amount         numeric(18,2) not null
);
```

Many cloud warehouses do not enforce foreign keys; declare them anyway as documentation
and test them (relationships tests in dbt, or an anti-join query).

## Gotchas

- **Fan-out.** Joining a fact to a table that is not unique on the join key multiplies
  measures. Test uniqueness of every dimension key and every bridge before trusting a sum.
- **Mixed grain.** Putting an order-level shipping fee on every order line overstates it.
  Allocate it across lines or keep it in an order-grain fact.
- **Type 2 joins on natural key.** Joining facts to a type 2 dimension by natural key
  returns one row per version. Facts must carry the surrogate key resolved at load time.
- **Late-arriving facts.** Resolve the dimension version by event timestamp, not load
  time, or old facts attach to today's attributes.
- **Null foreign keys.** Use the unknown member; count how many facts land on it and alert
  when that share grows.
- **One Big Table temptation.** A wide denormalised table is fine as a serving layer
  built from the star, not as a replacement for it: it loses conformed reuse and makes
  history changes expensive.
- **Many-to-many.** Patient to diagnoses, account to holders: use a bridge table with a
  weighting factor if measures must allocate, and document that unweighted sums double count.

## Verification

```sql
-- Grain holds: zero rows expected
select order_number, product_key, count(*) from fct_order_lines
group by 1, 2 having count(*) > 1;

-- Every fact row finds its dimension: zero rows expected
select f.customer_key from fct_order_lines f
left join dim_customer d on d.customer_key = f.customer_key
where d.customer_key is null;

-- Type 2 has exactly one current row per natural key: zero rows expected
select customer_id from dim_customer where is_current group by 1 having count(*) <> 1;
```

- Reconcile one total (net revenue for last month) against the source system or finance
  report. A star that disagrees with the ledger is wrong until explained.
- Run each of the business questions from the start; each should need one fact table.
- If a test fails, fix the grain or key resolution, not the report query.

## Output template

```markdown
**Process:** order line placed
**Grain:** one row per order line at time of placement
**Fact type:** transaction, insert-only
**Dimensions:** date (order, ship), customer (SCD2: segment, region; SCD1: email), product (SCD2: category), store
**Measures:** quantity, gross_amount, discount_amount, net_amount (all additive)
**Degenerate:** order_number
**Conformed with:** fct_returns (date, customer, product, store)
**Open questions:** does the business want returns by original or current customer region?
**Tests:** grain uniqueness, FK coverage, single current SCD row, revenue reconciles to ledger for 2025-09
```
