---
name: rag-evaluation
description: Measures RAG quality in two layers — retrieval (hit rate, recall@k, MRR, nDCG against labeled relevant chunks or documents) and generation (answer correctness, faithfulness to retrieved context, citation validity, abstention on unanswerable questions) — with test-set construction, LLM-judge calibration and per-segment reporting. Use when building a RAG test set, comparing chunking, embedding, hybrid or reranking changes, when a RAG assistant gives wrong or unsupported answers, or before shipping a retrieval change.
license: MIT
---

# RAG evaluation

Done well means: retrieval and generation are scored separately on the same labeled
question set, so every failure is attributed to a stage; metrics are reported at the k
actually sent to the model; unanswerable questions are part of the set; and any LLM
judge has a measured agreement with human labels.

## The two layers

| Layer | Question | Metrics | Grader |
|---|---|---|---|
| Retrieval | Did the right passages reach the prompt? | hit@k, recall@k, MRR, nDCG@k | Code, against labeled ids |
| Generation | Given those passages, is the answer right and supported? | correctness, faithfulness, citation validity, abstention accuracy | Code where possible, calibrated LLM judge otherwise |
| End to end | Did the user get a correct, supported answer? | correctness on full pipeline | Same as generation, on live retrieval |

Also run generation with **gold** context (the labeled relevant passages) once: if
answers are wrong even with perfect context, the problem is the prompt or model, not
retrieval.

## Workflow

- [ ] 1. Read `AGENTS.md`; find the retriever interface and any existing eval data
- [ ] 2. Build the test set (questions, relevant ids, reference answers, tags)
- [ ] 3. Log a run: retrieved ids per question, answer, citations
- [ ] 4. Score retrieval with `scripts/retrieval_metrics.py`
- [ ] 5. Score generation (code checks + calibrated judge)
- [ ] 6. Report by segment, compare against baseline, decide

### 2. Test set

```json
{"id": "q-041",
 "question": "Can I get a refund on an annual plan after 20 days?",
 "relevant": {"kb:refund-policy#4": 2, "kb:annual-plans#1": 1},
 "reference_answer": "Yes, annual plans are refundable within 30 days.",
 "answerable": true,
 "tags": ["billing", "policy", "en"]}
```

- 50–200 questions. Sources: real user queries from logs (best), support tickets,
  questions written by domain experts while reading the docs, and a small share of
  LLM-generated questions reviewed by a human (generated ones tend to copy the
  document's wording and overstate recall).
- Label relevance with grades (2 = answers it, 1 = useful context) by searching the
  corpus, not only the current retriever's results — otherwise you only measure what the
  system already finds.
- Include 10–15% unanswerable questions (`"relevant": {}`, `"answerable": false`) and
  multi-hop questions needing two passages.
- Label at document level as well as chunk level, or re-chunking invalidates labels;
  `--doc-level` in the script compares by the id part before `#`.
- Freeze a version of the set; add, do not edit.

### 3–4. Retrieval scoring

Write one line per question to `run.jsonl`:
`{"id": "q-041", "retrieved": ["kb:refund-policy#4", ...], "relevant": {...}, "tags": [...]}`

```bash
python3 scripts/retrieval_metrics.py run.jsonl --k 1,5,8,20 --by-tag --gate-recall 8:0.80
python3 scripts/retrieval_metrics.py run.jsonl --doc-level      # after re-chunking
```

The script (standard library only) prints hit rate, recall, precision and nDCG per k,
MRR, per-tag tables, the ids of questions where nothing relevant was retrieved, and
exits 1 when the recall gate fails. Questions without relevant ids are excluded from
retrieval averages and listed.

Reading the numbers:
- recall@k at the prompt's k is the ceiling for answer correctness.
- High recall@20, low recall@5 → ranking problem: add a reranker or hybrid search.
- Low recall@20 → candidate problem: extraction, chunking, embeddings, filters.
- MRR shows whether the best passage is first, which matters when context is truncated.

### 5. Generation scoring

Code checks first:
- **Citation validity**: every cited id is in the retrieved set (target 100%).
- **Abstention**: for `answerable: false`, the answer abstains (structured
  `answerable=false` field, not string matching).
- **Format**: schema validation if output is structured.

Judge for the rest (structured verdicts, strong pinned judge model, see `llm-evals`):

```text
FAITHFULNESS: Split the ANSWER into claims. For each claim, is it fully supported by
the CONTEXT? Output {"claims": [{"text", "supported": bool}], "verdict": pass|fail}.
pass only if every claim is supported.

CORRECTNESS: Does the ANSWER agree with the REFERENCE on the facts the question asks
about? Ignore style and extra correct detail. Output {"reasoning", "verdict"}.
```

Calibrate each judge on 50+ human-labeled answers; require ≥ 0.8 agreement before
using it as a gate. Report faithfulness and correctness separately: a faithful answer
from wrong passages is wrong, and a correct answer not supported by context is a
hallucination that happened to be right.

Libraries such as Ragas or DeepEval implement similar metrics; if the repo uses one,
keep it, but still check its judge prompts against human labels and pin the judge model.

### 6. Report and decide

Compare with the stored baseline on the same frozen set. Read per-tag tables — a
reranker can raise average recall while hurting one language or product area. Repeat
generation runs (3× for small sets) to see variance before claiming an improvement.

## Gotchas

- Labels built only from the current retriever's top results bias the eval toward the
  current system.
- Measuring recall@20 while sending 5 chunks to the model overstates quality.
- Re-chunking changes chunk ids; without doc-level labels every metric drops to zero.
- Judging faithfulness without giving the judge the exact context the generator saw.
- Synthetic-only test sets overestimate quality; real queries are messier.
- Skipping unanswerable questions rewards systems that always answer.

## Verification

- Script gate passes on the baseline run; a deliberately broken retriever (random ids)
  fails it.
- Gold-context run establishes the generation ceiling.
- Judge agreement with human labels reported per judge.

## Output contract

```markdown
**Test set:** rag-eval v3 — 140 questions (18 unanswerable, 22 multi-hop), 4 tags
**Change:** hybrid BM25+vector, rerank 40 → 8 (baseline: vector top-8)
| Metric | Baseline | Candidate |
|---|---|---|
| recall@8 | 0.74 | 0.86 |
| MRR | 0.58 | 0.71 |
| faithfulness | 0.89 | 0.93 |
| correctness | 0.77 | 0.84 |
| abstention accuracy | 0.67 | 0.83 |
| citation validity | 100% | 100% |
**Segments:** non-English recall@8 0.70 → 0.72 (flat; follow-up)
**Judge agreement:** faithfulness 0.88, correctness 0.84 (n=60)
```
