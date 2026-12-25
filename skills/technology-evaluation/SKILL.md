---
name: technology-evaluation
description: Evaluates libraries, frameworks, databases and SaaS vendors with must-have gates, a weighted scoring matrix backed by evidence, maintenance-health checks (release cadence, bus factor, OpenSSF Scorecard, licenses), a time-boxed proof of concept, and a weight-sensitivity check before recommending. Use when choosing between libraries or tools, comparing vendors, asked "should we use X or Y", or writing up a technology choice for review.
license: MIT
---

# Technology evaluation

A good evaluation is decided by the team's actual constraints, not by feature lists. Hard
requirements eliminate options before anything is scored, every score points at evidence
(a doc, a measurement, a PoC result), and the recommendation survives reasonable changes
to the weights.

## Workflow

```
- [ ] 1. Write the problem, constraints and decision deadline
- [ ] 2. Define gates (pass/fail) and weighted criteria, before looking at options
- [ ] 3. Long list (5-8), cut to a short list of 2-4 with the gates
- [ ] 4. Collect evidence per criterion; run health checks
- [ ] 5. Time-boxed PoC on the riskiest criterion
- [ ] 6. Score, run sensitivity, decide
- [ ] 7. Write the recommendation (and an ADR if the repo uses them)
```

### 1. Frame the decision

Read `AGENTS.md`, the dependency manifests and existing architecture docs first: the
current stack, language versions, deployment target and license policy are constraints.

```markdown
Problem: durable background jobs with retries for the Node API (~2M jobs/day)
Constraints: Node 22, Postgres + Redis already run in prod, AWS, team of 4, no new on-call system
Decision by: 2026-11-15 | Reversibility: medium (job definitions touch ~40 files)
```

Reversibility sets effort: a cheap-to-swap utility library needs an hour; a database or
vendor with lock-in deserves a PoC.

### 2. Criteria before candidates

Writing criteria after seeing options bakes in a favourite. Use gates for anything
non-negotiable and weights (summing to 100) for the rest.

| Kind | Typical criteria |
|---|---|
| Gates | Runs on our platform/language; license compatible with our distribution model; data residency; SSO/SOC 2 for vendors; budget ceiling |
| Fit | Solves the core use case; performance on *our* workload; API ergonomics |
| Operations | Operational burden, observability, upgrade path, failure modes |
| Health | Release cadence, maintainer count, issue response, security posture, funding |
| People | Team familiarity, hiring market, quality of docs |
| Cost | Licence or subscription at 1x and 10x scale, infra, migration effort |

### 3. Short list

Find candidates from the ecosystem's own sources (package registry search, awesome lists,
the docs of tools you already use), then apply gates. Record why each long-list option
was dropped in one line.

### 4. Evidence and health checks

Collect evidence per criterion with links. Health signals need network (approve if the
sandbox blocks it):

```bash
npm view bullmq time --json | tail -5             # release dates
npm view bullmq license maintainers
gh api repos/taskforcesh/bullmq --jq '{stars: .stargazers_count, pushed: .pushed_at, open_issues: .open_issues_count, archived: .archived}'
gh api "repos/taskforcesh/bullmq/contributors?per_page=10" --jq '.[] | "\(.contributions)\t\(.login)"'
curl -s https://api.deps.dev/v3/systems/npm/packages/bullmq | jq '.versions[-1]'
scorecard --repo=github.com/taskforcesh/bullmq    # OpenSSF Scorecard; needs GITHUB_AUTH_TOKEN
```

| Signal | Healthy | Concern |
|---|---|---|
| Last release | Within 6 months | Over 12 months with open bugs |
| Active maintainers | 3+ with merge rights | One person does over 80% of commits |
| Issue response | Maintainer reply within weeks | Hundreds of unanswered issues |
| Security | Advisories handled, Scorecard 6+ | Unpatched CVEs, no security policy |
| License | Permissive or matches policy | AGPL, SSPL or BSL for a distributed or hosted product (check with legal) |
| Governance | Foundation or several companies | Single vendor that recently relicensed similar projects |

Stars measure popularity, not quality. Weight them low.

For SaaS vendors add: pricing at 10x volume, data export format, SLA and status-page
history, SOC 2 / ISO reports, sub-processors, contract exit terms. Procurement and RFPs
go to `$vendor-evaluation`.

### 5. Proof of concept

Spike only the riskiest unknown, time-boxed (half a day to two days), in a branch or
scratch directory:

- Use production-shaped data and the real deployment target where possible.
- Define pass criteria before starting ("p95 enqueue < 10 ms at 500 jobs/s on a t3.medium").
- Record numbers, surprises, and hours spent: effort itself is evidence of ergonomics.
- Follow `$benchmark-comparisons` if the PoC compares performance.

Never commit PoC code to main or add the dependency to the real manifest without the user
agreeing to the choice.

### 6. Score and test sensitivity

Score 1-5 per criterion, each cell with a one-line justification. Then run the bundled
script, which drops options failing a gate, normalises totals to 100 and checks whether a
+/-50% change to any single weight changes the winner:

```bash
python3 scripts/score_matrix.py matrix.csv
python3 scripts/score_matrix.py matrix.csv --swing 0.3
```

```csv
criterion,weight,BullMQ,Temporal,Celery
Runs on our stack (Node),gate,1,1,0
Fit for core use case,30,4,5,4
Operational burden,25,4,2,3
Maturity and maintenance,20,4,4,5
Team familiarity,15,5,2,3
Cost,10,5,3,5
```

Interpreting results:
- Lead under 5 points: a tie. Decide on the top risk or on reversibility, and say so.
- Winner flips under one weight swing: the decision hinges on that criterion; confirm its
  weight with the user explicitly.
- Scores that are all 3s: you lack evidence, not a decision.

## Gotchas

- Evaluating the demo, not the day-2 work: upgrades, backups, debugging at 3 a.m.
- Benchmarks from the vendor's site use their workload. Measure yours.
- Hidden costs: per-seat pricing growth, egress, support tiers, migration effort.
- "Incumbent" bias works both ways: existing tools carry known pain; new tools carry
  unknown pain. Score both honestly.
- Licence changes (open source to source-available) have happened repeatedly; check the
  licence history, not just the current file.
- Do not install candidate packages into the project to "try them". Use a scratch
  directory or worktree.

## Verification

- Every gate and score cell links to evidence or a PoC result.
- `score_matrix.py` output is included, with the sensitivity line.
- The recommendation names the main risk and how to detect it early.
- A reviewer can trace why each long-list option was dropped.

## Output template

```markdown
# Evaluation: <capability> (<date>)
**Recommendation:** <option>, with <main risk> mitigated by <action>.
**Decision needed by:** <date> | **Reversibility:** low / medium / high

## Constraints and gates
## Options considered (and why dropped)
## Scoring matrix
| Criterion (weight) | A | B | Evidence |
## Sensitivity
<script output summary>
## PoC results
## Risks and exit plan
```

Record the final choice with `$architecture-decision-records` if the repo keeps ADRs.
