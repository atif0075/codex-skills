---
name: llm-classification
description: Builds text classifiers on LLMs - label taxonomy and decision rules, zero-shot and few-shot prompts with enum-constrained structured output, confidence from logprobs or self-consistency, calibration with expected calibration error, abstain and human-review thresholds, and evaluation with per-class precision, recall, macro F1 and a confusion matrix via a bundled script. Use when routing tickets, tagging intent or sentiment, triaging content, replacing a keyword or regex classifier with an LLM, or deciding whether to fine-tune or train a small model instead.
license: MIT
---

# LLM classification

An LLM classifier is done when labels have written decision rules, outputs are
constrained to the label set, quality is reported per class on a labeled test set that
was never used to write the prompt, and every prediction carries a confidence that is
calibrated well enough to route low-confidence cases to a fallback.

## Inspect first

- Read `AGENTS.md` and find the provider client wrapper, existing labels and any labeled
  data (support exports, moderation queues, spreadsheets).
- Ask for or find 200+ labeled examples. Without them you can prototype, but you cannot
  claim accuracy. If none exist, label a sample first (see synthetic-data-generation only
  for augmenting rare classes, never as the test set).
- Check volume and latency budget: 10 requests/day and 10M requests/day lead to
  different designs.

## Design the taxonomy before the prompt

1. Write each label as a name plus a one-sentence definition plus "includes / excludes"
   lines. Most classifier errors are taxonomy errors.
2. Make labels mutually exclusive, or explicitly switch to multi-label (a list output).
3. Add an `other` or `unclear` label. Forcing a choice inflates confident errors.
4. Order matters for ties: state a precedence rule ("if both billing and bug, choose bug").
5. Two humans label the same 100 items; if they agree under ~85%, fix the definitions
   before blaming the model.

## Prompt and output

Constrain the output with structured outputs so the model cannot invent labels.

```python
from enum import Enum
from pydantic import BaseModel
from openai import OpenAI

class Label(str, Enum):
    billing = "billing"
    bug = "bug"
    feature_request = "feature_request"
    other = "other"

class Result(BaseModel):
    reason: str        # short; generated before the label, it improves borderline cases
    label: Label

SYSTEM = """Classify the support message into exactly one label.
billing: charges, refunds, invoices, plan changes. Excludes: bugs in the billing page (bug).
bug: product behaves incorrectly or errors. Includes: billing page errors.
feature_request: asks for new capability. Excludes: complaints about existing behaviour (bug).
other: anything else, or not enough information.
Precedence: bug > billing > feature_request > other."""

client = OpenAI()
resp = client.responses.parse(
    model=MODEL,
    instructions=SYSTEM,
    input=[*FEW_SHOT, {"role": "user", "content": text}],
    text_format=Result,
)
result = resp.output_parsed
```

Few-shot selection:
- Start zero-shot. Add examples only for confusions the eval shows.
- Use 1-3 examples per confused pair, chosen near the decision boundary, balanced across
  labels. Do not copy test items into the prompt.
- For large label sets (50+), retrieve the k most similar labeled examples per input
  (embedding search) instead of a fixed list.

Keep `reason` short (one sentence) or drop it for latency-critical paths; measure both.

## Confidence

| Method | When | How |
|---|---|---|
| Token logprobs | Non-reasoning models that expose logprobs; single-token labels | Request `logprobs` with `top_logprobs` (Chat Completions: `logprobs=True, top_logprobs=5`); softmax over label tokens' logprobs |
| Self-consistency | Any model, moderate volume | Sample N=5 at temperature ~0.7; confidence = share of votes for the majority label |
| Verbalized confidence ("0-100") | Last resort | Poorly calibrated; recalibrate before using as a threshold |
| Small trained head on embeddings | High volume, stable labels | Logistic regression on embeddings gives calibrated probabilities cheaply |

Reasoning models usually do not return logprobs; use self-consistency or a separate
classifier for confidence. Make labels single, distinct first tokens (`A`, `B`, `C` or
short words) when relying on logprobs.

## Calibration and abstention

- Report ECE on the test set. Under 0.05 is good; above 0.1 means thresholds will not
  mean what they say.
- Fix miscalibration with temperature scaling or isotonic regression fitted on a
  validation split (scikit-learn `IsotonicRegression`), never on the test split.
- Choose an abstain threshold from the reliability table: route predictions below it to
  a human or a stronger model. Report coverage (share auto-labeled) and accuracy on the
  covered set together.

## Evaluation

Produce a CSV with `gold,pred,confidence` for the held-out test set, then:

```bash
python3 scripts/classification_report.py results.csv --min-macro-f1 0.85
```

It prints accuracy, per-class precision/recall/F1, macro F1, the confusion matrix and a
calibration table with ECE, and exits 1 if macro F1 is below the gate. Use it in CI to
block prompt or model changes that regress.

Read results like this:
- Macro F1, not accuracy, when classes are imbalanced. A 95% majority class makes 95%
  accuracy meaningless.
- Confusion matrix cells point to taxonomy fixes (definitions, precedence) before prompt tweaks.
- A label with predictions but zero gold support means the model is inventing a category
  or the gold data lacks it.

## Model and cost choices

- Start with a small, fast model. Move up only for classes where it fails.
- Cascade: cheap model first; escalate to a stronger model when confidence is under the
  threshold. Report the share escalated and blended cost per 1k items.
- Above ~1M items/month with stable labels, compare against fine-tuning
  (openai-fine-tuning) or a trained classifier on embeddings; LLM zero-shot is often 10-100x
  the cost at equal quality.
- Batch offline backfills with the Batch API (openai-batch-api).

## Workflow

- [ ] Read `AGENTS.md`; locate labeled data and the client wrapper
- [ ] Write label definitions, includes/excludes, precedence; measure human agreement
- [ ] Split data: dev (prompt iteration), validation (calibration), test (final report)
- [ ] Zero-shot baseline with enum structured output; run the report
- [ ] Add targeted few-shot examples for the top confusions; rerun on dev only
- [ ] Add confidence, calibrate on validation, pick abstain threshold
- [ ] Final run on test; record model, prompt hash, macro F1, ECE, coverage, cost
- [ ] Add the CI gate

## Output template

```markdown
## Classifier report: <name>
Model: <id>  Prompt: <hash>  Test set: <n> items (<date range>, <source>)
Macro F1: 0.87  Accuracy: 0.91  ECE: 0.04
Abstain threshold 0.70 -> coverage 88%, accuracy on covered 0.95
Top confusions: bug -> billing (14), feature_request -> other (9)
Cost: $0.42 per 1k items, p95 latency 610 ms
Changes since last run: <what changed and the delta>
```

## Gotchas

- Iterating on the prompt while looking at test results leaks the test set into the
  prompt. Freeze the test set and look at it only for final numbers.
- Label names leak meaning: renaming `other` to `spam_or_other` changes predictions.
  Re-evaluate after any rename.
- Input truncation silently drops the decisive sentence in long texts; classify a
  summary or the first and last N tokens deliberately.
- Distribution shift: re-sample production data monthly and re-run the report.
