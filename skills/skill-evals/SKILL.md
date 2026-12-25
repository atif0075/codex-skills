---
name: skill-evals
description: Tests Codex skills like code, checking catalog visibility and description truncation via codex debug prompt-input, trigger precision and recall over positive and near-miss prompts with repeated codex exec --json runs, and output correctness with regex, schema or script checks, scored by a bundled standard-library script suitable for CI. Use when the user wants to know whether a skill triggers reliably, compare two descriptions, catch regressions after editing a skill, or set up evals for a skill library.
license: MIT
---

# Evaluating Codex skills

A skill is proven when it appears in the catalog with its trigger words intact, loads
for the requests it was written for, stays out of near-miss requests, and produces a
checked result once loaded, measured over repeated runs on a fixed model and version.

## Three layers of evals

| Layer | Question | Cost | Tool |
|---|---|---|---|
| Catalog | Is the skill listed, and how much of its description does the model see? | Free, offline | `codex debug prompt-input` + `scripts/trigger_check.py catalog` |
| Trigger | Does Codex read `SKILL.md` on the right prompts and only those? | 1 model run per case per repetition | `codex exec --json` + `scripts/trigger_check.py runs` |
| Output | Once loaded, is the result correct? | Same runs, plus checks | `output_regex`, `--output-schema`, project tests |

Always start with the catalog check: a skill that is not listed, or whose description
is cut before its trigger phrases, cannot trigger reliably no matter how good the body is.

## Workflow

```
- [ ] 1. Catalog check
- [ ] 2. Write cases: positives, near-misses, explicit invocation
- [ ] 3. Prepare an isolated fixture repo
- [ ] 4. Run each case 3 times on a pinned model
- [ ] 5. Score and read the failures
- [ ] 6. Change one thing, rerun everything, log the result
- [ ] 7. Wire into CI for skill changes
```

### 1. Catalog check

```bash
cd fixture-repo
codex debug prompt-input "probe" > /tmp/prompt.json
python3 scripts/trigger_check.py catalog pdf-tools --input /tmp/prompt.json \
  --skill-md .agents/skills/pdf-tools/SKILL.md
```

It prints the catalog size, where the skill was found, the description text the model
actually sees, and how much was truncated. With many installed skills Codex shortens
descriptions to fit its catalog budget (2% of the context window by default,
`skills.max_context_tokens` up to 10000) and may omit skills with a warning. Fix
truncation by front-loading trigger words, not by raising the budget.

### 2. Write cases

`evals/cases.json`:

```json
[
  {"id": "pos-rotate", "prompt": "Rotate page 3 of docs/contract.pdf by 90 degrees", "expect": true,
   "output_regex": "(?i)rotat"},
  {"id": "pos-no-keyword", "prompt": "The scanned invoice is sideways, fix it", "expect": true},
  {"id": "pos-merge", "prompt": "Combine these three PDFs into one file", "expect": true},
  {"id": "neg-docx", "prompt": "Convert the README to a Word document", "expect": false},
  {"id": "neg-image", "prompt": "Rotate logo.png by 90 degrees", "expect": false},
  {"id": "neg-generic", "prompt": "Fix the failing unit test in tests/api", "expect": false}
]
```

Guidelines:

- 8-15 positives with varied phrasing, including ones that never use the skill's
  obvious keywords (the "sideways invoice" case).
- 8-15 negatives that are near misses: the neighbouring skill's territory, the same
  verb on a different file type, the same file type with an unrelated task.
- One explicit case (`"Use $pdf-tools to ..."`) as a sanity check; it should always
  load, so it does not measure the description.
- Write cases from real user requests where possible.

### 3. Fixture repo

- A small git repo containing the files the prompts mention, with the skill at
  `.agents/skills/<name>/`.
- Run from the fixture root so repo skills resolve. User skills in `~/.agents/skills`
  and system skills also load; that is realistic competition, but note it in results.
- `--ignore-user-config` keeps personal MCP servers and settings out of the run (auth
  still comes from `CODEX_HOME`).
- Trigger evals run fine in `--sandbox read-only`; output evals that edit files need
  `workspace-write` and a fresh copy of the fixture per run.

### 4. Run

```bash
MODEL=gpt-6.1-sol
mkdir -p evals/runs
jq -c '.[]' evals/cases.json | while read -r c; do
  id=$(jq -r .id <<<"$c"); prompt=$(jq -r .prompt <<<"$c")
  for r in 1 2 3; do
    codex exec --json --ephemeral --ignore-user-config --sandbox read-only -m "$MODEL" \
      "$prompt" > "evals/runs/$id.$r.jsonl" 2>/dev/null
  done
done
```

Record `codex --version` and the model with the results; triggering changes with both.
Budget: cases x 3 runs x tokens per run; use the cheapest model that matches what users
run, and do not use Fast tiers.

### 5. Score

```bash
python3 scripts/trigger_check.py runs pdf-tools --cases evals/cases.json --runs-dir evals/runs
```

A run counts as triggered when a command or tool call references
`<name>/SKILL.md`. A positive passes when at least 2 of 3 runs trigger (default
`--threshold 0.66`); a negative passes when at most 1 of 3 does. `output_regex` must
match the final message of every run. The script prints a per-case table, precision
and recall, and exits 1 on any failure.

Targets before shipping: precision >= 0.9 and recall >= 0.8 on the case set, zero
failures on the explicit case.

Read the failing transcripts, not just the score:

```bash
jq -r 'select(.item.type=="command_execution") | .item.command' evals/runs/neg-image.2.jsonl
```

### 6. Iterate one variable at a time

| Failure pattern | Change |
|---|---|
| Positives without keywords miss | Add the user's words and situations to the description's "Use when" |
| Near-miss negatives trigger | Add scope limits ("PDF files only; not images or Word") |
| Triggers but output wrong | Fix the body: steps, commands, verification |
| Not in catalog / truncated | Rename folder to match `name:`, shorten and front-load the description |
| Two skills compete | Sharpen both descriptions' boundaries; consider explicit-only for one |

Rerun the whole case set after every change and keep a log:

```markdown
| Date | Change | Model / CLI | Precision | Recall | Failures |
|---|---|---|---|---|---|
| 10-28 | baseline | gpt-6.1-sol / 0.165.0 | 0.78 | 0.83 | 4 |
| 10-28 | scoped to PDF only | gpt-6.1-sol / 0.165.0 | 1.00 | 0.83 | 1 |
```

### 7. CI

Run catalog checks on every PR touching `.agents/skills/` (free). Run trigger evals on
a label or nightly, since they spend tokens; fail the job on script exit code 1. Keep
the API key scoped to the eval step only.

## Gotchas

- One run per case is noise; model sampling flips borderline cases. Use 3 runs minimum,
  5 for borderline skills.
- `$name` in the prompt is explicit invocation and bypasses the description; never
  count it toward trigger quality.
- Detection relies on the agent reading `SKILL.md` through a command or tool; if a
  future client loads skills another way, update the detection string.
- Over-fitting: a description that lists every eval prompt verbatim passes the eval and
  fails real users. Hold out a few cases you never look at while tuning.
- Results do not transfer across models or major CLI versions; re-run after upgrades.
