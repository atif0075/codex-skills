---
name: full-text-search
description: Builds application search with Meilisearch, Typesense, OpenSearch or Postgres full-text search - engine choice, document shape, searchable and filterable fields, typo tolerance, synonyms, ranking, faceting, sync from the database, zero-downtime reindex through aliases or index swaps, scoped search keys for multi-tenant data, and relevance testing with judged queries. Use when adding a search box or autocomplete, results feel irrelevant, the index drifts from the database, a reindex causes downtime, or choosing between search engines.
license: MIT
---

# Full-text search

Done well means: the engine fits the data size and team, documents are shaped for the
queries users actually type, the index stays in sync through an idempotent pipeline, a
reindex never takes search down, and relevance changes are judged against a fixed query set
rather than one person's spot checks.

## Choose the engine

| Situation | Default | Why |
|---|---|---|
| Already on Postgres, under ~a few million rows, basic relevance is enough | Postgres FTS (`tsvector` + GIN) | No new infrastructure; transactional consistency |
| Product or content search with typo tolerance, instant results, small team | Meilisearch | Sensible defaults, simple settings API, tenant tokens |
| Same, with strict schema, high QPS, in-memory speed | Typesense | Typed schema, aliases, scoped API keys, clustering |
| Large corpora, complex analyzers, aggregations, logs plus search | OpenSearch (or Elasticsearch) | Full control of analyzers and BM25, horizontal scale |
| Managed, no ops, budget available | Algolia (`algolia-search`) | Hosted |
| Semantic or hybrid keyword + vector ranking | Add vectors to the chosen engine or `hybrid-search-reranking` | Keyword search alone misses paraphrases |

Self-hosting a search engine is new infrastructure: confirm the user wants to run it.

## Before changing anything

1. Read `AGENTS.md`; find existing search code (`rg -n "meilisearch|typesense|opensearch|elasticsearch|tsvector|to_tsquery|ILIKE"`).
2. Collect 30-100 real queries (search logs, support tickets, product owner) with the
   results that should rank first. This is the relevance test set; without it, tuning is guessing.
3. List filters, sorts and facets the UI needs, and the expected document count and growth.

## Document design

- One document per thing users want back (a product, not a product-variant row), denormalised:
  include category names, brand name, tags, not foreign keys.
- Separate fields by role:
  - **searchable** (title, description, brand, sku), ordered by importance,
  - **filterable / facetable** (tenant_id, category, price, in_stock, visibility),
  - **sortable** (price, created_at, popularity),
  - **display-only** (image URL, slug), not searchable.
- Keep documents small; huge bodies hurt relevance and memory. Index a summary plus key fields.
- Use the database primary key as the document ID so upserts are idempotent.
- Include `tenant_id` and visibility fields on every document in multi-tenant data.

## Sync from the database

| Approach | Use when |
|---|---|
| Transactional outbox + worker upserting changed IDs | Default; reliable and replayable (`outbox-pattern`) |
| CDC (Debezium, logical replication) | Many tables or services feed the index (`cdc-debezium`) |
| Periodic full rebuild | Small datasets (under ~100k docs) or as a nightly safety net |
| Synchronous write to the engine in the request | Avoid: couples request latency and failure to the search cluster |

- Workers re-read the current row by ID and upsert (or delete if gone or hidden). Never
  index the event payload directly; events arrive out of order.
- Batch upserts (1k-10k docs per request) and respect the engine's async task model
  (Meilisearch tasks, OpenSearch refresh interval).
- Track drift: a nightly job compares counts and a sample of `updated_at` values between DB
  and index, and alerts on mismatch.

## Zero-downtime reindex

Settings or mapping changes usually require a rebuild. Always build beside, then swap:

1. Create `products_v{n+1}` with new settings.
2. Bulk load from the database; also apply live changes to both indexes while loading
   (dual-write in the sync worker), or replay the outbox from the load start.
3. Verify counts and run the relevance test set against the new index.
4. Swap: Meilisearch `POST /swap-indexes`, Typesense alias update, OpenSearch `_aliases`
   with remove and add in one call.
5. Keep the old index for a rollback window, then delete it after user confirmation.

The application always queries the alias or stable name, never a versioned index.

## Relevance tuning loop

1. Run the judged query set; record per query whether the expected result is in the top 1/3/10.
   Track MRR or nDCG@10, plus the zero-result rate from production logs.
2. Change one thing: attribute order or weights, synonyms, stop words, typo settings, ranking rules.
3. Rerun; keep the change only if the metric improves without breaking previously good queries.
4. Add new failing real queries to the set as they come in.

Common wins: field weighting (title over description), synonyms for domain vocabulary,
disabling typo tolerance on SKUs and codes, boosting by popularity or in-stock as a
tie-breaker rather than overriding text relevance.

## Security

- Never ship admin or master keys to the browser. Use search-only keys.
- Multi-tenant: enforce `tenant_id` on the server or with engine-signed scoped keys
  (Meilisearch tenant tokens, Typesense scoped search keys) whose filter the client cannot change.
- Filter out unpublished, deleted and permission-restricted documents in the index itself
  or with an enforced filter; do not rely on the UI.
- Sanitize user input inserted into filter expressions; build filters from allowlisted fields.

## Engine specifics

Read [references/engines.md](references/engines.md) when writing the actual settings,
schema, mapping, bulk import, alias swap or Postgres FTS SQL for the chosen engine.

## Workflow checklist

- [ ] Gather judged queries, filters, facets and data volume
- [ ] Choose the engine; confirm new infrastructure with the user
- [ ] Design the document and field roles
- [ ] Build the sync pipeline (outbox or CDC) and a drift check
- [ ] Configure settings; load into a versioned index; swap the alias
- [ ] Run the relevance set; tune one change at a time
- [ ] Add scoped keys or server-side filters for tenancy and visibility

## Verification

- Index count equals the count of searchable rows in the DB (within the sync lag).
- Updating a row's title in the DB shows up in search within the documented lag.
- Deleting or unpublishing a row removes it from results.
- The relevance metric on the judged set meets or beats the previous baseline.
- A search-only or tenant-scoped key cannot read another tenant's documents or change settings.
- p95 search latency measured at expected QPS (`load-testing`).

## Gotchas

- `ILIKE '%term%'` is not search: no ranking, no stemming, no index use. Replace it.
- Changing filterable or sortable attributes in Meilisearch triggers a full reindex of that index.
- OpenSearch dynamic mapping guesses types from the first document; define mappings explicitly.
- Typesense keeps the index in RAM: size memory for the whole dataset plus headroom.
- Stemming and stop words are language-specific; mixed-language content needs per-language fields.
- Autocomplete on every keystroke without debouncing (150-250 ms) multiplies load.
- For deep OpenSearch or Elasticsearch mapping design, use `elasticsearch-mappings`.
