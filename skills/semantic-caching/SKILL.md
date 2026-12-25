---
name: semantic-caching
description: Designs and tunes semantic caches for LLM responses - exact-match layer first, embedding similarity lookup second, cache keys scoped by model, prompt version, tools, tenant and user, eligibility rules that keep personalized and time-sensitive answers out, and a similarity threshold chosen from labeled query pairs with a bundled sweep script. Covers Redis with RedisVL, pgvector and in-process stores. Use when LLM costs or latency are dominated by repeated questions, when adding GPTCache or a Redis semantic cache, or when a cache is serving wrong answers to similar-looking queries.
license: MIT
---

# Semantic caching

A semantic cache is worth shipping only when its false-hit rate is measured and below an
agreed target (typically 1-2% of hits), it never crosses tenant or user boundaries, and
it is invalidated automatically when the prompt, model or source data changes. Hit rate
is the second goal, not the first.

## Decide whether to cache at all

| Situation | Decision |
|---|---|
| Same exact requests repeat (FAQ bots, templated calls, evals re-runs) | Exact-match cache only; no embeddings needed |
| Paraphrased repeats of stable, non-personal questions | Exact + semantic |
| Answers depend on user data, account state, time, or retrieved documents that change | Do not cache the final answer; cache retrieval or embeddings instead |
| Provider already discounts repeated prefixes | Use provider prompt caching first (see prompt-caching-cost); it is free of false hits |
| Agents with tool calls and side effects | Never replay cached tool actions; cache only pure read tools' results |

Estimate the upside before building: sample a week of logs, embed the queries, and count
how many have a near neighbour that a human would accept as the same question. If fewer
than ~10% do, a semantic cache costs more in complexity than it saves.

## Architecture

```text
request
  -> normalize (trim, collapse whitespace, lowercase only if case never matters)
  -> eligibility check (personal? time-sensitive? tools with side effects? -> bypass)
  -> exact key lookup  hash(scope + normalized prompt)        -> hit: return
  -> embed prompt, vector search within the same scope, k=1   -> similarity >= T: return
  -> call model
  -> store (only if response is complete, not refused, not an error)
```

Scope is part of every key and every vector filter:

```python
scope = {
    "model": "gpt-5-mini",                 # model id actually called
    "prompt_version": PROMPT_SHA[:12],     # hash of system prompt + few-shot examples
    "tools": TOOLS_SHA[:12],               # tool definitions change answers
    "tenant": tenant_id,                   # never share across tenants
    "locale": "en",
    "temperature_bucket": "det",           # cache only low-temperature calls
}
```

When any scope field changes, old entries simply stop matching. That is the main
invalidation mechanism; TTL is the backstop.

## Reference implementation (Redis + RedisVL)

RedisVL ships a `SemanticCache` (import path `redisvl.extensions.cache.llm` in current
releases; older versions used `redisvl.extensions.llmcache`). Its `distance_threshold` is
cosine distance, so similarity 0.94 means `distance_threshold=0.06`.

```python
from redisvl.extensions.cache.llm import SemanticCache
from redisvl.query.filter import Tag

cache = SemanticCache(
    name="answers_v3",
    redis_url=REDIS_URL,
    distance_threshold=0.06,        # from the threshold sweep, not a guess
    ttl=7 * 24 * 3600,
    filterable_fields=[{"name": "tenant", "type": "tag"},
                       {"name": "prompt_version", "type": "tag"}],
)

flt = (Tag("tenant") == tenant_id) & (Tag("prompt_version") == PROMPT_SHA[:12])
if hits := cache.check(prompt=q, num_results=1, filter_expression=flt):
    return hits[0]["response"]
answer = call_model(q)
cache.store(prompt=q, response=answer,
            filters={"tenant": tenant_id, "prompt_version": PROMPT_SHA[:12]})
```

With Postgres, store `(scope_hash, embedding vector, prompt, response, created_at)` and
query `ORDER BY embedding <=> $1 LIMIT 1` filtered by `scope_hash`; see pgvector-search for
index choice. In-process (dict + numpy) is fine for a single worker and under ~50k entries.

Use the same embedding model for store and lookup, and include its name in the scope.
Re-embedding with a new model means a new cache, not a migration.

## Choosing the threshold

Do not copy a threshold from a blog post; it depends on the embedding model and domain.

1. From logs, take 300-1000 queries. For each, find its nearest neighbour among earlier
   queries with the production embedding model and record the cosine similarity.
2. Label each pair: would the neighbour's answer be correct for this query? Be strict:
   "reset password" vs "reset 2FA" is a 0 even at similarity 0.93.
3. Run the sweep:

```bash
python3 scripts/threshold_sweep.py pairs.csv --min-precision 0.98 --step 0.01
```

It prints hit rate and precision per threshold and recommends the lowest threshold that
meets the precision target. It exits non-zero if none does; then do not enable semantic
hits, keep exact-match only.

4. Re-run the sweep whenever the embedding model, prompt or domain changes.

## Eligibility rules (bypass the cache)

- The prompt contains user-specific data (names, account ids, "my order") or the retrieved
  context differs per user.
- The question is time-relative ("today", "latest", "current price").
- The response came from a temperature above ~0.3 or was explicitly regenerated by the user.
- The response is a refusal, an error, truncated (`max_output_tokens`), or failed validation.
- Numbers, negations or entity names differ between query and neighbour. A cheap guard:
  extract numbers and capitalized entities from both; if the sets differ, treat as a miss
  even above the threshold.

## Operations

- Emit metrics: exact hits, semantic hits, misses, bypasses, mean similarity of hits,
  lookup latency. Semantic lookup should add under ~20 ms p95; if embedding takes longer
  than the saved model call on misses, the cache is a net loss.
- Sample 1% of semantic hits for human or LLM-judge review weekly; track false-hit rate.
- Provide a purge path per tenant and per prompt version, and honour data deletion
  requests: cached answers can contain user content.
- Mark cached responses in logs and traces (`cache: semantic, similarity: 0.95`) so
  debugging a wrong answer does not start at the model.

## Workflow

- [ ] Read `AGENTS.md`, find where LLM calls are made and what is already cached
- [ ] Measure repeat potential from logs before building
- [ ] Implement exact-match layer with full scope in the key
- [ ] Add eligibility checks and the bypass path
- [ ] Build labeled pairs and run `scripts/threshold_sweep.py`
- [ ] Add semantic layer behind a flag with the chosen threshold
- [ ] Add metrics, hit sampling and purge commands
- [ ] Enable for a slice of traffic and compare quality and cost

## Verification

- Unit tests: a different tenant, prompt version or model never hits; time-relative and
  personal prompts bypass; refusals and truncated responses are not stored.
- Replay a held-out labeled set through the cache: false-hit rate at or below the target.
- A/B or shadow mode for a week: cost per conversation down, user feedback and eval
  scores unchanged.

## Gotchas

- Short queries ("pricing?", "help") sit close to many others in embedding space; require
  a minimum query length for semantic hits.
- Negations embed almost identically: "can I cancel" vs "can I not cancel" score above
  0.95 with many models.
- Caching the final answer of a RAG system freezes stale documents; include the index
  version in the scope or cache only retrieval results.
- A cache warm-up from synthetic questions creates entries no real user asked; it inflates
  hit metrics without saving money.
