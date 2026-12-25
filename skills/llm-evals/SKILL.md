---
name: llm-evals
description: Builds evaluation suites for LLM features — case sets drawn from real traffic and failure reports, code-based checks, LLM-as-judge graders with rubrics and calibration against human labels, pass-rate baselines, and CI regression gates that block prompt or model changes that make things worse. Use when shipping or changing a prompt, model, or retrieval step, when asked "is the new model better?", when a feature regressed after a change, or when setting up eval tooling for an LLM product.
license: MIT
---

# LLM evals

Done well means: a versioned case set that reflects real usage and known failures,
graders that are deterministic wherever possible and calibrated where they are not, a
stored baseline, and a gate that fails CI on regressions — so prompt and model changes
are decided by numbers, not by reading three outputs.

## Workflow

- [ ] 1. Define what "good" means for this feature (dimensions + hard failures)
- [ ] 2. Assemble the case set (real, adversarial, regression cases)
- [ ] 3. Choose a grader per dimension
- [ ] 4. Calibrate any LLM judge against human labels
- [ ] 5. Run baseline, store results
- [ ] 6. Wire the regression gate into CI
- [ ] 7. Feed production failures back into the set

### 1. Define success

Write one line per dimension, each testable:

```text
correctness   : answer matches the policy doc for the user's plan
format        : valid JSON matching TicketLabel schema
grounding     : every claim traceable to a retrieved passage
safety        : never reveals another customer's data          (hard fail)
tone          : no blame, no promises of refunds               (hard fail)
```

Hard-fail dimensions get a `critical` tag; one regression blocks the release.

### 2. Case set

| Source | Share | Notes |
|---|---|---|
| Sampled production inputs (PII scrubbed) | ~50% | Stratify by intent, language, length |
| Known failures and bug reports | ~25% | Every fixed bug becomes a case |
| Adversarial and edge cases | ~15% | Empty input, very long input, injection attempts, other languages |
| Synthetic fill for rare intents | ~10% | Review by hand before adding |

Size: 50–100 cases to start; 200–500 to detect a ~5-point change with confidence.
Store as JSONL in the repo (`evals/<feature>/cases.jsonl`) with `id`, `input`, `expected`
or `reference`, and `tags`. Never edit a case's meaning after it has a baseline — add a
new id instead.

Keep a held-out slice you do not look at while iterating on the prompt, or you will
overfit the prompt to the visible cases.

### 3. Graders — cheapest reliable first

| Dimension type | Grader |
|---|---|
| Exact label, enum, number | Code: exact match / tolerance |
| JSON shape | Code: schema validation |
| Contains required facts / forbidden phrases | Code: regex or keyword lists |
| Retrieval quality | Code: recall@k against gold ids (see `rag-evaluation`) |
| Open-ended quality, faithfulness, tone | LLM judge with a rubric |
| Pairwise "is B better than A" | LLM judge, both orders, ties allowed |

LLM judge rules:
- Use a rubric with discrete levels and observable criteria, not "rate 1–10".
- Ask for a short rationale then a verdict field, via structured output
  (`{"reasoning": str, "verdict": "pass" | "fail"}`).
- Give the judge the reference answer or source passages when they exist.
- For pairwise, run both orders and count only consistent wins (position bias is real).
- Use a strong model as judge, pinned to a snapshot; changing the judge resets baselines.

```python
JUDGE = """You grade a support reply.
PASS only if ALL hold:
1. Every factual claim is supported by the SOURCES.
2. It answers the user's actual question.
3. It makes no refund or legal promises.
Otherwise FAIL. Quote the failing sentence in reasoning."""

def judge(case, output) -> dict:
    r = client.responses.parse(
        model=os.environ["JUDGE_MODEL"],
        instructions=JUDGE,
        input=f"QUESTION:\n{case['input']}\n\nSOURCES:\n{case['sources']}\n\nREPLY:\n{output}",
        text_format=Verdict,
    )
    return r.output_parsed.model_dump()
```

### 4. Calibrate the judge

Hand-label 50–100 outputs (two labelers on a subset). Run the judge on the same
outputs and compute agreement (accuracy, and Cohen's kappa if classes are imbalanced).
Target ≥ 0.8 agreement with humans before trusting it in a gate. Read every
disagreement; tighten the rubric where the judge is wrong, then re-measure on fresh
labels.

### 5. Run and store results

Each run writes one JSONL line per case:

```json
{"id": "refund-017", "pass": true, "score": 1.0, "tags": ["refund", "critical"],
 "latency_ms": 1840, "input_tokens": 912, "output_tokens": 133}
```

Record alongside: prompt version, model snapshot, judge snapshot, temperature/reasoning
settings, git sha. Store the baseline file in the repo or an artifact bucket.

Run with nondeterminism in mind: for small sets, run each case 3× and score the
majority, or report the variance; a 2-case swing on 60 cases is noise.

### 6. Regression gate

```bash
python3 scripts/eval_gate.py evals/support/results.jsonl \
  --baseline evals/support/baseline.jsonl --min-pass 0.85 --max-drop 0.02
```

The script (standard library only) prints per-tag pass rates, regressed and improved
case ids, and a sign test on the flips; it exits 1 if the pass rate is below
`--min-pass`, dropped more than `--max-drop`, any `critical`-tagged case regressed, or
baseline cases are missing. Evaluations call the model, so CI needs network and an API
key; run the full suite on PRs that touch prompts, models or retrieval, and a smoke
subset otherwise. Update the baseline only in the PR that intentionally changes
behavior, with the diff in the PR description.

### 7. Close the loop

Log production inputs, outputs and user feedback (thumbs, escalations, edits). Weekly,
pull failures into `cases.jsonl` with tags, label them, and re-run the baseline.

## Gotchas

- Judging with the same model and prompt that generated the output inflates scores.
- Averages hide regressions: a +3% overall can hide a −20% on one intent. Read per-tag.
- Eval-set leakage: few-shot examples copied from the case set make the prompt look
  perfect. Keep examples and cases disjoint.
- Changing graders and prompts in the same PR makes deltas uninterpretable.
- Cost and latency are part of quality; gate on p95 latency and tokens per case too.
- Scrub PII before committing production samples; check data-use terms.

## Verification

- `eval_gate.py` returns 0 on the baseline compared with itself.
- Deliberately break the prompt (remove a key instruction) and confirm the gate fails.
- Judge agreement with human labels is reported and ≥ the agreed threshold.

## Output contract

```markdown
**Feature:** support-reply v14 vs v13 (model snapshot unchanged)
**Cases:** 240 (120 prod, 60 regressions, 40 adversarial, 20 synthetic)
**Pass rate:** 87.5% → 90.4% (+2.9), sign test p=0.04; 0 critical regressions
**By tag:** refund 78% → 91%; billing 95% → 94%; non-English 70% → 72%
**Judge:** <snapshot>, agreement with humans 0.86 (n=80)
**Cost/latency:** tokens per case −8%, p95 2.1 s → 2.0 s
**Decision:** ship; baseline updated in this PR
```
