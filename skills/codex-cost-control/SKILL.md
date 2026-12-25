---
name: codex-cost-control
description: Measures and reduces Codex token usage and spend with /status, /usage, codex exec --json usage events and a bundled usage summarizer, then cuts waste through model and effort choice, Fast and Ultrafast tier discipline, subagent and auto-review limits, leaner AGENTS.md and MCP context, prompt-cache-friendly sessions and CI trigger hygiene. Use when the user hits Codex usage limits, sees credits or API bills rise, wants a budget for automated Codex jobs, or asks how to make their plan's allowance last longer.
license: MIT
---

# Controlling Codex usage and cost

Cost is under control when you know tokens per task type, the expensive multipliers
(Fast tiers, subagents, high effort, big context) are used on purpose, automation has a
budget that fails loudly, and the cheapest setting that meets the quality bar is the
default.

## How Codex is billed

| Sign-in | What is consumed | Where to look |
|---|---|---|
| ChatGPT plan | Plan usage limits (time windows and weekly limits vary by plan), then credits if purchased | `/status` (remaining limits), `/usage daily`/`weekly`/`cumulative`, the Codex usage dashboard |
| Business / Enterprise credits | Workspace credits per token, per-user spend controls | Workspace analytics, Analytics API |
| API key (`CODEX_API_KEY`, `codex login --with-api-key`) | API token pricing | API platform usage pages |

ChatGPT Work and Codex share the same usage. Cloud tasks can consume more than local
messages; reviews triggered on GitHub count as code review usage, local reviews count
as general usage.

## Multipliers to know

| Lever | Effect on usage |
|---|---|
| Fast mode (`/fast`, `service_tier = "fast"`) | 2.5x included usage (2x purchased credits) |
| Ultrafast (eligible plans) | 8x included usage (6x credits) |
| `ultra` effort / subagents | Each subagent does its own model and tool work |
| Higher reasoning effort | More reasoning output tokens and longer turns |
| `approvals_reviewer = "auto_review"` | Extra model calls per reviewed approval |
| Image generation | Uses limits roughly 3-5x faster |
| Every enabled MCP server, skill and AGENTS.md byte | Paid on every turn as input |

## Workflow

```
- [ ] 1. Measure a baseline per task type
- [ ] 2. Find the top two cost drivers
- [ ] 3. Apply the cheapest effective levers
- [ ] 4. Put budgets on automation
- [ ] 5. Re-measure and record the new default
```

### 1. Measure

Interactive: run `/status` at the start and end of a representative task and note
usage; `/usage weekly` for the trend.

Headless: always run with `--json` so usage is captured:

```bash
codex exec --json --sandbox workspace-write "$(cat task.md)" > runs/task-$(date +%s).jsonl
python3 scripts/sum_usage.py runs/*.jsonl
python3 scripts/sum_usage.py runs/*.jsonl --rates 1.25,0.125,10   # IN,CACHED,OUT per 1M, your price sheet
```

The script totals `turn.completed` usage per file (input, cached input, output,
reasoning output), prints the cache-hit percentage, and with `--rates` an estimate in
whatever unit you pass. `cached_input_tokens` is counted as part of `input_tokens`.
SDK users get the same numbers from `turn.usage`.

### 2. Find the drivers

| Symptom in the numbers | Likely driver |
|---|---|
| Input tokens huge, cache% low | Context churn: new sessions for every small task, edited AGENTS.md mid-run, giant tool outputs |
| Input huge, cache% high | Long sessions re-sending big history; heavy fixed preamble (MCP tools, skills, AGENTS.md) |
| Output or reasoning tokens high | Effort too high for the task, verbose reports, ultra/subagents |
| Many turns per task | Vague prompt without done-criteria, failing test loop, approvals bouncing |
| Spend spikes on schedule | CI or scheduled tasks firing on every push or too often |

### 3. Levers, cheapest first

1. **Prompt precision.** State files, constraints and done-criteria; ask for concise
   output ("report in 5 bullets"). Fewer turns beats every other lever.
2. **Model and effort.** Use the lightest model and effort that pass (see
   codex-model-selection). Keep high effort and Astra for tasks that need them.
3. **Fixed context.** Trim root AGENTS.md, nest package rules, disable unused MCP servers
   and skills (see codex-context-budget).
4. **Reading habits.** Search before reading, read line ranges, cap command output with
   `tail`; a 5,000-line log read once stays in history.
5. **Session shape.** Keep related work in one session so the stable prefix is cached;
   compact at milestones; start a new session for unrelated work rather than dragging
   a long history along.
6. **Tier discipline.** Fast or Ultrafast only when someone is waiting; never for
   overnight or CI jobs.
7. **Fan-out discipline.** Subagents, `ultra` and parallel worktrees only when the task
   splits into genuinely independent parts.
8. **Automation hygiene.** Trigger CI Codex jobs on a label or failure, not every push;
   reduce scheduled task frequency; skip runs when nothing changed.

### 4. Budgets for automation

```bash
codex exec --json "$PROMPT" > run.jsonl
codex_status=$?
python3 scripts/sum_usage.py run.jsonl --budget 1500000 || {
  echo "Codex run exceeded token budget or produced no usage"; exit 1; }
exit "$codex_status"
```

`--budget` exits 2 when input plus output tokens exceed the limit, so the CI step fails
and someone looks at the run. Enterprise admins can also set per-user spend controls.
In the SDK, enforce the same with `AbortSignal` timeouts and a check on `turn.usage`.

### 5. Re-measure

Repeat the baseline tasks with the new settings; keep a change only if quality holds.

## Gotchas

- Reaching the limit mid-turn lets the current turn finish (subject to fair use); the
  next message waits for a reset or credits. Plan long jobs around reset times shown in
  `/status`.
- An API key in the environment (`CODEX_API_KEY`) bills the API account, not the plan.
  Check `codex login status` when bills look wrong.
- Retrying a failing `codex exec` in a loop multiplies cost with no new information;
  cap retries at one and inspect the log.
- Memory generation, automatic review and recaps run extra model work in the
  background; disable what you do not use.
- Credit and API prices change. Never hard-code a price sheet in docs; pass current
  rates to the script.

## Output template

```markdown
## Codex usage review (last 14 days)
| Task type | Runs | Avg tokens | Cache % | Main driver | Change | New avg |
|---|---|---|---|---|---|---|
| CI fix-forward | 42 | 1.9M | 31% | full log piped in | tail -n 300, Luna medium | 0.6M |
| Feature work | 18 | 3.4M | 78% | Fast mode always on | Fast only when pairing | -40% usage |
Budgets: CI job fails above 1.5M tokens (scripts/sum_usage.py --budget).
```
