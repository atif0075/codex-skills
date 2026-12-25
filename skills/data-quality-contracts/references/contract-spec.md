# Contract spec format

This is the format `scripts/contract_check.py` reads. It is deliberately small. If the
organization already uses the Open Data Contract Standard (ODCS) or the `datacontract`
CLI, keep that format; the concepts below map one-to-one, and the breaking-change rules
still apply.

## Full example

```yaml
contract: shop.orders
version: 1.2.0
description: Orders placed in the web and mobile checkout. One row per order.
owner:
  team: checkout
  contact: "#checkout-oncall"
  alert: pagerduty:checkout-data        # where failing checks route
consumers:
  - team: finance-analytics
    contact: "#fin-data"
    uses: [order_id, customer_id, amount, currency, status, placed_at]
dataset:
  kind: table                            # table | topic | file | api
  location: postgres://shop/public.orders
  warehouse_location: raw_shop.orders
primary_key: [order_id]
fields:
  - name: order_id
    type: integer
    required: true
    unique: true
  - name: customer_id
    type: integer
    required: true
  - name: status
    type: string
    required: true
    enum: [placed, paid, shipped, cancelled, refunded]
  - name: amount
    type: number
    required: true
    min: 0
    max: 1000000
  - name: currency
    type: string
    required: true
    pattern: "^[A-Z]{3}$"
  - name: placed_at
    type: timestamp
    required: true
  - name: shipped_at
    type: timestamp
    required: false
  - name: refund_amount
    type: number
    required: false
    min: 0
semantics:
  - name: refund_not_above_amount
    kind: compare
    left: refund_amount
    op: "<="
    right: amount
    tolerance_pct: 0               # share of rows allowed to violate before failing
  - name: shipped_orders_have_ship_time
    kind: required_when
    when: {field: status, in: [shipped]}
    then_required: [shipped_at]
    tolerance_pct: 0.1
service_levels:
  freshness:
    timestamp_field: placed_at
    max_delay_minutes: 60
  volume:
    period: day
    min_rows: 500
    max_change_pct: 60             # vs trailing median of same weekday
change_policy:
  notice_days_for_breaking: 14
  deprecation: "Breaking changes ship as a new major version; old version kept for notice_days_for_breaking."
```

## Field types

| Contract type | Postgres | Snowflake | BigQuery | Avro | Protobuf | JSON value check |
|---|---|---|---|---|---|---|
| `string` | text, varchar | VARCHAR | STRING | string | string | str |
| `integer` | int, bigint | NUMBER(38,0) | INT64 | int, long | int32, int64 | int (not bool) |
| `number` | numeric, double | NUMBER, FLOAT | NUMERIC, FLOAT64 | double, decimal | double | int or float |
| `boolean` | boolean | BOOLEAN | BOOL | boolean | bool | bool |
| `timestamp` | timestamptz | TIMESTAMP_TZ/NTZ | TIMESTAMP | long timestamp-micros | google.protobuf.Timestamp | ISO 8601 string |
| `date` | date | DATE | DATE | int date | google.type.Date | YYYY-MM-DD |
| `object` | jsonb | VARIANT/OBJECT | JSON/STRUCT | record | message | dict |
| `array` | array, jsonb | ARRAY | ARRAY | array | repeated | list |

CSV samples carry no types, so `check-sample` parses each cell: integers must match
`^-?\d+$`, numbers must parse as float, booleans must be one of true/false/1/0/t/f
(case-insensitive), timestamps and dates must parse as ISO 8601. Empty cells are nulls.

## Field keys

| Key | Meaning |
|---|---|
| `name` | Column or JSON key |
| `type` | One of the types above |
| `required` | `true` means never null or missing |
| `unique` | Values never repeat within the checked sample |
| `enum` | Allowed values; anything else is a violation |
| `min` / `max` | Inclusive numeric bounds |
| `pattern` | Regex the string value must fully match (Python `re.fullmatch`) |
| `pii` | Optional classification label (email, phone, ...) for masking tools |
| `deprecated` | Optional; `true` means consumers should migrate off; removal still needs a major bump |

## Semantic rule kinds

| Kind | Keys | Violation when |
|---|---|---|
| `compare` | `left`, `op` (`<`,`<=`,`>`,`>=`,`==`,`!=`), `right` (field name or literal number) | both sides non-null and comparison false |
| `required_when` | `when: {field, in: [...]}`, `then_required: [fields]` | `when` matches and any `then_required` is null |

`tolerance_pct` is the share of checked rows allowed to violate (default 0). Put the
tolerance in the contract so loosening it is a visible, versioned change.

## What counts as a breaking change

Breaking means a correct consumer of the old version can break or silently compute
wrong numbers against the new version.

| Change | Breaking? | Why |
|---|---|---|
| Field removed | yes | Consumers selecting it fail |
| Field renamed | yes | Same as remove plus add |
| Type changed | yes | Casts and arithmetic change; even int to number changes rounding/equality |
| `required: true` to `false` | yes | Consumers assumed non-null (joins, sums) |
| `required: false` to `true` | no | Stricter for producer only |
| New enum value | yes | Exhaustive case/when mappings silently miss it |
| Enum value removed | no | Consumers just never see it |
| `min`/`max` loosened or removed | yes | Consumers relied on the range |
| `min`/`max` tightened | no | |
| `pattern` changed or removed | yes | Unknown whether looser |
| `unique` removed | yes | Joins can fan out |
| `primary_key` changed | yes | Dedup and merge logic depends on it |
| Freshness `max_delay_minutes` increased | yes | Consumer SLAs depend on it |
| Volume `min_rows` lowered | no (check only) | Reported as a note |
| Semantic rule removed or tolerance raised | yes | Consumers relied on the invariant |
| New optional field | no | |
| New required field | no | |

Semver: breaking changes require a major version bump (`1.4.0` to `2.0.0`). Additive
changes bump minor. Description and contact changes bump patch.

The breaking-change detector exits 1 when breaking changes exist without a major bump.
With `--allow-major`, a major bump makes it exit 0 while still printing the list, so the
PR shows exactly what consumers must handle. Use `--strict` to fail on any breaking
change regardless of version (for frozen datasets).

## Versioning a breaking change in practice

For tables: add the new column alongside the old, backfill, mark the old field
`deprecated: true` (minor bump), notify consumers with the `notice_days_for_breaking`
window, then remove it (major bump). For topics: publish to a new versioned topic
(`orders.v2`) for the notice window, dual-write, then retire v1.

## Mapping to producer schemas

- Postgres DDL: `required: true` corresponds to `NOT NULL`; `enum` to a `CHECK (status IN (...))`
  or a Postgres enum type; `unique` to a unique index. Adding these to the OLTP table is
  optional and is the producer team's migration decision.
- Avro: `required: false` corresponds to a union with `null` and a `null` default.
  Adding an enum symbol in Avro also needs a `default` symbol for reader compatibility.
- Protobuf: proto3 fields are optional by presence; enforce `required` in the producer's
  validation layer (for example protovalidate) or in `check-sample` tests.
- JSON Schema: `required` array, `enum`, `minimum`/`maximum`, `pattern` map directly.
