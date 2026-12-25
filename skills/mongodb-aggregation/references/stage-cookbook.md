# Aggregation stage cookbook

Recipes for patterns that come up after the basics. Each one names the stages, the index
that makes it fast, and the trap to test for.

## SQL to aggregation map

| SQL | Aggregation |
|---|---|
| `WHERE` | `$match` (before grouping) |
| `SELECT a, b` | `$project` / `$set` / `$unset` |
| `GROUP BY` + aggregates | `$group` |
| `HAVING` | `$match` after `$group` |
| `ORDER BY ... LIMIT` | `$sort` + `$limit` |
| `JOIN` | `$lookup` (+ `$unwind` or `$first` for to-one) |
| `UNION ALL` | `$unionWith` |
| `COUNT(DISTINCT x)` | `$group` by x then `$count`, or `$addToSet` + `$size` for small sets |
| `CASE WHEN` | `$switch` / `$cond` |
| Window functions | `$setWindowFields` |
| `INSERT ... SELECT` / upsert | `$merge` |

## Page of results plus total count

```javascript
[
  { $match: filter },
  { $sort: { createdAt: -1, _id: -1 } },
  { $facet: {
      items: [{ $skip: page * size }, { $limit: size }, { $project: { title: 1, createdAt: 1 } }],
      total: [{ $count: "n" }]
  }},
  { $project: { items: 1, total: { $ifNull: [{ $first: "$total.n" }, 0] } } }
]
```

The `total` branch still scans every match. For large result sets, show "1000+" using a
capped count (`$limit: 1001` before `$count`) or use `countDocuments` with a cached value.
Deep `$skip` is linear; use range pagination on `{ createdAt, _id }` for infinite scroll.

## Find duplicates before adding a unique index

```javascript
[
  { $group: { _id: { email: { $toLower: "$email" } }, ids: { $push: "$_id" }, n: { $sum: 1 } } },
  { $match: { n: { $gt: 1 } } },
  { $sort: { n: -1 } }
]
```

Run with `allowDiskUse` on big collections. Resolving duplicates (deleting or merging
documents) is a data change: show the list to the user and get confirmation first.

## Latest document per key

```javascript
[
  { $match: { deviceId: { $in: ids } } },
  { $sort: { deviceId: 1, at: -1 } },              // index { deviceId: 1, at: -1 }
  { $group: { _id: "$deviceId", latest: { $first: "$$ROOT" } } }
]
```

With the matching index, MongoDB can use a DISTINCT_SCAN-style plan for `$sort` + `$group`
with `$first`. Check explain; `$top` does not always get that optimization.

## Pivot rows to columns

```javascript
[
  { $group: { _id: { month: "$month", region: "$region" }, total: { $sum: "$amount" } } },
  { $group: { _id: "$_id.month", pairs: { $push: { k: "$_id.region", v: "$total" } } } },
  { $project: { month: "$_id", _id: 0, byRegion: { $arrayToObject: "$pairs" } } }
]
```

Keys passed to `$arrayToObject` must be strings; convert with `$toString`.

## Conditional counts in one pass

```javascript
{ $group: {
    _id: "$storeId",
    paid: { $sum: { $cond: [{ $eq: ["$status", "paid"] }, 1, 0] } },
    refunded: { $sum: { $cond: [{ $eq: ["$status", "refunded"] }, 1, 0] } },
    refundRate: { $avg: { $cond: [{ $eq: ["$status", "refunded"] }, 1, 0] } }
}}
```

## Array manipulation without $unwind

```javascript
{ $set: {
    paidItems: { $filter: { input: "$items", as: "i", cond: { $eq: ["$$i.status", "paid"] } } },
    itemTotal: { $sum: { $map: { input: "$items", as: "i", in: { $multiply: ["$$i.qty", "$$i.unitCents"] } } } },
    skus: { $reduce: { input: "$items", initialValue: [], in: { $setUnion: ["$$value", ["$$this.sku"]] } } }
}}
```

Per-document array math avoids multiplying documents and a regrouping stage.

## Combine collections

```javascript
db.orders_2025.aggregate([
  { $match: { customerId } },
  { $unionWith: { coll: "orders_2026", pipeline: [{ $match: { customerId } }] } },
  { $sort: { createdAt: -1 } },
  { $limit: 50 }
])
```

Put the `$match` inside the `$unionWith` pipeline so the second collection uses its index.

## Incremental rollups with $merge

Keep a high-water mark (last processed `_id` or timestamp) in a small `jobs` collection:

```javascript
const since = db.jobs.findOne({ _id: "daily_revenue" }).watermark;
db.orders.aggregate([
  { $match: { updatedAt: { $gt: since } } },
  { $group: { _id: { $dateTrunc: { date: "$paidAt", unit: "day", timezone: "UTC" } } } },
  // recompute each touched day fully, then $merge with whenMatched: "replace"
]);
```

Recompute affected buckets fully rather than adding deltas, so late or updated documents
cannot double count. Use `whenMatched: "merge"` only when the pipeline produces partial fields.

## Time series gap filling

```javascript
[
  { $match: { sensorId, at: { $gte: start, $lt: end } } },
  { $group: { _id: { $dateTrunc: { date: "$at", unit: "hour" } }, avg: { $avg: "$value" } } },
  { $project: { _id: 0, hour: "$_id", avg: 1 } },
  { $densify: { field: "hour", range: { step: 1, unit: "hour", bounds: [start, end] } } },
  { $fill: { sortBy: { hour: 1 }, output: { avg: { method: "linear" } } } }
]
```

## Pipelines for change streams and views

- Change stream pipelines accept only a subset of stages (`$match`, `$project`, `$set`,
  `$unset`, `$replaceRoot`, `$redact` and similar); no `$group` or `$lookup`.
- Standard views (`db.createView`) run their pipeline on every read and cannot be indexed;
  for heavy reports use a `$merge` target collection instead (an on-demand materialized view).

## Atlas Search and Vector Search

`$search`, `$searchMeta` and `$vectorSearch` must be the first stage and run on Atlas (or
self-managed deployments with the search process). Filter inside the search operator
(`filter` clause) rather than in a later `$match` so pagination and limits stay accurate.
