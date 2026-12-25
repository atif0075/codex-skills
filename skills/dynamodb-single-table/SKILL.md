---
name: dynamodb-single-table
description: Designs DynamoDB tables from an access-pattern list - single-table key design with PK and SK prefixes, item collections, overloaded and sparse GSIs, adjacency lists, uniqueness and optimistic locking with condition expressions, TransactWriteItems, pagination, TTL, write sharding for hot keys - and checks the design with a bundled access-pattern validator. Covers AWS SDK v3 DocumentClient code and when single-table is the wrong choice. Use when modeling a new DynamoDB table, adding an access pattern or GSI, fixing Scan-heavy or throttled tables, or reviewing ElectroDB or DynamoDB Toolbox entities.
license: MIT
---

# DynamoDB single-table design

Done well means: every access pattern in the written list is served by one `GetItem` or
`Query` (or a small fixed number) on the table or a GSI, no hot path uses `Scan` or a
filter that discards most items, writes that must agree happen in one condition or
transaction, and the key design survives the next three patterns the product will ask for.

## When not to use single-table

Use separate tables (still query-first) when entities share no access patterns, when teams
own them separately, when you need per-entity streams, backups or capacity settings, or when
the workload is analytics. Ad hoc querying and joins belong in a relational store or an
export to S3/Athena. State the choice and the reason in the design.

## Workflow

- [ ] Read `AGENTS.md`; find IaC (CDK, SAM, Terraform, SST) and the data layer (raw SDK v3,
      ElectroDB, DynamoDB Toolbox).
- [ ] List entities and their relationships (ERD in a few lines).
- [ ] Write the access-pattern table with the user. Every read and write, with frequency.
- [ ] Design primary keys so most patterns hit the base table's item collections.
- [ ] Add GSIs only for patterns the base table cannot serve; overload them across entities.
- [ ] Write sample items per entity with every key attribute.
- [ ] Encode the design as JSON and run the validator script.
- [ ] Write the data-access functions and integration tests against DynamoDB Local or a
      dev table.

### Access-pattern table

| # | Pattern | Index | Key condition | Notes |
|---|---|---|---|---|
| 1 | Get customer profile | table | `PK = CUSTOMER#<id>`, `SK = PROFILE` | GetItem |
| 2 | Customer orders, newest first | table | `PK = CUSTOMER#<id>`, `SK begins_with ORDER#` | `ScanIndexForward=false` |
| 3 | Find customer by email | GSI1 | `GSI1PK = EMAIL#<email>` | uniqueness item too |
| 4 | Open orders by status, oldest first | GSI2 (sparse) | `GSI2PK = STATUS#OPEN#<shard>` | only open orders carry GSI2 keys |

## Key design rules

- Generic key names (`PK`, `SK`, `GSI1PK`, `GSI1SK`) so one table holds many entities.
- Prefix values with the entity type: `CUSTOMER#123`, `ORDER#2026-10-28T10:00:00Z#9f2c`.
- Put items read together under one partition key (an item collection) and make the sort
  key order match the read order. ISO-8601 timestamps and zero-padded numbers sort correctly.
- High-cardinality partition keys. A partition serves at most about 3 000 RCU and 1 000 WCU;
  a constant PK (`ORDERS`) or a single hot tenant throttles regardless of table capacity.
- Store an `entityType` attribute on every item for filtering exports and debugging.
- Item size limit is 400 KB. Large blobs go to S3 with a pointer.

## GSI patterns

| Pattern | How |
|---|---|
| Inverted index (many-to-many) | GSI with `GSI1PK = SK`, `GSI1SK = PK` to query the relationship from the other side |
| Overloaded GSI | Different entities write different meanings into `GSI1PK`/`GSI1SK` |
| Sparse index | Write GSI keys only on items that should appear (open orders, flagged users); remove the attributes to drop them |
| Write sharding for hot GSI keys | `STATUS#OPEN#<0-9>` with a random or hashed suffix; query all shards in parallel and merge |

- GSIs are eventually consistent only; `ConsistentRead` is rejected on them.
- Project only needed attributes (`KEYS_ONLY` or `INCLUDE`) for large items to cut write cost.
- Each GSI adds write cost for every item that carries its keys.
- LSIs must be created with the table and cap each item collection at 10 GB; prefer GSIs.

## Writes that must agree

Uniqueness on a non-key attribute (email) with a transaction:

```ts
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, TransactWriteCommand, QueryCommand, UpdateCommand } from "@aws-sdk/lib-dynamodb";

const doc = DynamoDBDocumentClient.from(new DynamoDBClient({}));

await doc.send(new TransactWriteCommand({
  TransactItems: [
    { Put: { TableName, Item: { PK: `CUSTOMER#${id}`, SK: "PROFILE", email, entityType: "Customer",
              GSI1PK: `EMAIL#${email}`, GSI1SK: "CUSTOMER" },
             ConditionExpression: "attribute_not_exists(PK)" } },
    { Put: { TableName, Item: { PK: `UNIQUE#EMAIL#${email}`, SK: "UNIQUE", customerId: id },
             ConditionExpression: "attribute_not_exists(PK)" } },
  ],
}));
```

Optimistic locking with a version attribute:

```ts
await doc.send(new UpdateCommand({
  TableName,
  Key: { PK: `CUSTOMER#${customerId}`, SK: `ORDER#${createdAt}#${orderId}` },
  UpdateExpression: "SET #s = :s, version = version + :one",
  ConditionExpression: "version = :v",
  ExpressionAttributeNames: { "#s": "status" },
  ExpressionAttributeValues: { ":s": "PAID", ":v": expectedVersion, ":one": 1 },
}));
```

- Catch `ConditionalCheckFailedException` and `TransactionCanceledException` (inspect
  `CancellationReasons`) and map them to domain errors, not 500s.
- Transactions take up to 100 actions and 4 MB, cost double, and conflict with concurrent
  writes to the same items. Keep them for invariants, not bulk loads.
- Counters: `ADD viewCount :one` is atomic; avoid read-modify-write.
- Use `ExpressionAttributeNames` for reserved words (`status`, `name`, `date`, ...).

## Reads

```ts
const res = await doc.send(new QueryCommand({
  TableName,
  KeyConditionExpression: "PK = :pk AND begins_with(SK, :sk)",
  ExpressionAttributeValues: { ":pk": `CUSTOMER#${id}`, ":sk": "ORDER#" },
  ScanIndexForward: false,
  Limit: 25,
  ExclusiveStartKey: cursor, // from the previous page's LastEvaluatedKey
}));
```

- Query returns at most 1 MB per call; always handle `LastEvaluatedKey`. Encode it as an
  opaque, signed or encrypted cursor for clients; never accept raw keys from users.
- `Limit` applies before `FilterExpression`; a filtered page can come back empty with more
  data remaining.
- `FilterExpression` still charges for every item read. If a pattern filters out most
  items, it needs a key design or sparse GSI instead.
- `BatchGetItem` (up to 100 keys) and `BatchWriteItem` (up to 25 puts/deletes) can partially
  fail: retry `UnprocessedKeys`/`UnprocessedItems` with backoff.

## Validate the design

Write the design as JSON (table keys, GSIs, sample items with key templates, patterns) and
run the bundled checker from the skill folder:

```bash
python3 scripts/check_access_patterns.py --example > design.json   # starting template
python3 scripts/check_access_patterns.py design.json
```

It fails when a pattern targets a missing index, uses a sort-key condition on an index
without a sort key, asks for consistent reads on a GSI, or has a key shape no sample item
writes. It warns on Scans, filters, constant partition keys and GSIs no item populates.
Fix every error before writing code.

## Operations

- TTL: store epoch seconds in a `ttl`-style attribute; deletion happens asynchronously
  (often within days, not on time), so filter expired items in reads that care.
- Capacity: on-demand for new or spiky workloads; provisioned with auto scaling once
  traffic is steady and cost matters.
- Backfilling a new GSI key onto existing items is a scan-and-update job: run it throttled,
  idempotently, and with user confirmation against production.
- Deleting items in bulk, dropping a GSI, or deleting a table requires explicit user
  confirmation; enable point-in-time recovery before risky migrations.
- Local testing: DynamoDB Local (Docker image `amazon/dynamodb-local`) or a dev table; the
  AWS CLI and SDK calls need network and credentials, so ask before running them.

## Gotchas

- Designing keys around entities instead of patterns produces a relational schema in
  DynamoDB that needs Scans.
- Numbers in sort keys sort lexicographically when stored as strings: zero-pad them.
- Changing a key format later means rewriting every item; version prefixes help (`v2#...`).
- `Scan` with parallel segments is for exports and migrations only.
- Hot keys hide in GSIs: a low-cardinality GSI partition key (status, type, date) throttles writes to the base table.

## Output

```markdown
## DynamoDB design: <table>
**Entities:** <list with key templates>
| Entity | PK | SK | GSI1PK | GSI1SK | Other GSIs |
**Access patterns:** <table: #, pattern, index, key condition>
**Invariants:** <uniqueness items, conditions, transactions>
**Hot-key risks and mitigations:** <sharding, sparse indexes>
**Validator:** check_access_patterns.py result (0 errors, warnings explained)
```
