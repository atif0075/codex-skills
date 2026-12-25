---
name: technical-debt-triage
description: Builds a technical debt register from evidence - git churn and complexity hotspots, incident and bug links, slow builds, outdated dependencies, TODO markers and developer pain - scores each item by cost of delay against effort and risk, and turns the top items into scoped, fundable work with a definition of done, instead of a wish list of rewrites. Includes a hotspot script. Use when asked to assess tech debt, decide what to refactor first, make the case for a cleanup sprint, prioritise a debt backlog, or explain to managers why delivery is slowing down.
license: MIT
---

# Technical debt triage

Triage is done when every item on the register names where the debt lives, what it
costs today in hours, incidents or lost velocity, what fixing it takes, and what "paid"
looks like, and the top few items are scheduled work with owners. Debt that slows nobody
down is not urgent, however ugly it looks.

## Principles

- Debt is measured by interest, not by ugliness: the extra time, defects and risk it
  causes every month. Code that never changes accrues almost no interest.
- Hotspots (high change frequency combined with high complexity) are where interest is
  paid. Start there.
- Prefer incremental paydown inside feature work over big-bang rewrites. A rewrite is a
  last resort that needs its own business case (see strangler-fig-migration).
- Some debt was a good trade. Record the decision; do not shame it.

## Workflow

```
- [ ] 1. Agree scope and horizon with the user (one service? whole repo? next quarter?)
- [ ] 2. Gather evidence (hotspots, incidents, build times, dependencies, team pain)
- [ ] 3. Build the register: one row per debt item, with location and evidence
- [ ] 4. Score each item (interest, effort, risk) and classify
- [ ] 5. Pick a paydown strategy per item
- [ ] 6. Turn the top 3-5 into tickets with a definition of done
- [ ] 7. Agree how progress will be measured
```

## Step 2: gather evidence

Run the hotspot script first; it needs only git and the standard library:

```bash
python3 scripts/debt_hotspots.py --since 12.months --top 25
python3 scripts/debt_hotspots.py --path services/billing --ext .py --csv hotspots.csv
```

It ranks files by commits in the window times an indentation-weighted size (a cheap
complexity proxy), and shows author count and TODO/FIXME/HACK markers per file. Paths are
relative to the repository root. Read the top ten files before believing the ranking:
generated code, fixtures and large config files can rank high and should be excluded.

Other evidence, cheapest first:

| Signal | How |
|---|---|
| Bug density | `git log --since=12.months --format=%s -- <path> \| rg -ci "fix\|bug"`; issue tracker labels by component |
| Incidents | Postmortems and incident tickets that name a component |
| Change coupling | Files that always change together across modules signal a missing abstraction (`git log --name-only` and count pairs) |
| Build and test time | CI duration trends; slowest test files |
| Dependency age | `npm outdated`, `pip list --outdated`, `go list -m -u all`, `cargo outdated` (network needed) |
| Known-vulnerable deps | `npm audit`, `pip-audit`, `govulncheck ./...` (network needed) |
| Type and lint suppressions | `rg -c "@ts-ignore\|eslint-disable\|# type: ignore\|noqa\|nolint"` |
| Developer pain | Ask the user or team: "Which area do you dread changing, and why?" |

Interviews matter: the hotspot script cannot see a fragile deployment process or a
manual release step that costs a day every week.

## Step 3: the register

Keep it as a Markdown table or CSV in the repo (`docs/tech-debt.md`), not only in a
tracker, so it is reviewed with code.

```markdown
| ID | Item | Location | Evidence | Interest (per month) | Effort | Risk if ignored | Type |
|---|---|---|---|---|---|---|---|
| TD-1 | Order pricing in one 1,900-line function | src/orders/pricing.py | #1 hotspot (score 48k); 7 of 12 pricing bugs last year | ~3 dev-days slower features, 0.6 bugs | M (2 wks) | High: pricing errors hit revenue | Reckless-inadvertent |
| TD-2 | CI takes 38 min | .github/workflows/ci.yml | p50 38 min; 25 PRs/day | ~16 dev-hours waiting | S (3 days) | Medium | Tooling |
| TD-3 | Python 3.9 runtime (EOL) | Dockerfile, pyproject | EOL Oct 2025; blocks library upgrades | Security exposure | M | High | Platform |
```

Quantify interest even roughly; "about 3 developer-days per month" persuades in a way
"messy code" never does. State the assumption behind every number.

## Step 4: score and classify

Use a simple, explainable score. Recommended default:

```text
priority = (interest x 3 + risk x 2) / effort        each on a 1-5 scale
```

| Score band | Action |
|---|---|
| Top 3-5 by priority | Schedule as explicit work this quarter |
| High interest, high effort | Break into incremental steps; pay down inside features touching it |
| Low interest, any effort | Leave it; record and revisit in 6 months |
| High risk, low interest (security, EOL runtimes, unsupported deps) | Treat as risk work with a date, not a debt preference |

Tag each item with a cause so patterns show up: deliberate shortcut, outdated design (the
domain changed), missing tests, tooling, platform/dependency, knowledge loss.

## Step 5: paydown strategies

| Strategy | When |
|---|---|
| Boy-scout rule inside features | Debt is in a hotspot that is changed weekly anyway; add 10-20% to those tickets |
| Dedicated slice of capacity (for example 20%) | Steady backlog of medium items |
| Focused project with a goal | One item dominates (CI time, a framework upgrade) |
| Strangler-fig replacement | Component is beyond incremental repair and business-critical |
| Accept and document | Low interest; or the code is scheduled for retirement |
| Delete | The feature is unused (see dead-code-removal) |

Pair every structural change with tests first (legacy-code-characterization) and small
behaviour-preserving steps (safe-refactoring).

## Step 6: make it fundable

Each scheduled item becomes a ticket:

```markdown
### TD-1: Split order pricing into tested rules
**Problem:** pricing.py is the #1 hotspot; 7 of 12 pricing bugs in 2025 originated here.
**Cost today:** pricing features take ~2x estimate; 0.6 production bugs per month.
**Plan:** characterization tests -> extract discount, tax, shipping rules -> remove legacy path.
**Done when:** each rule module < 300 lines with unit tests; pricing bug rate tracked for 2 releases.
**Effort:** ~2 weeks, 1 engineer. **Risk while doing it:** medium; behind flag `pricing-rules-v2`.
```

## Gotchas

- Lines of code and cyclomatic complexity alone rank stable, ugly, harmless code as
  urgent. Always combine with churn or defect data.
- Rewrites justified only by taste routinely take 3x their estimate and freeze features.
  Require measured interest before approving one.
- A register nobody revisits becomes a graveyard. Review it quarterly; close items that
  stopped costing anything.
- Do not start refactoring during triage. Triage produces decisions and tickets; changes
  follow in their own reviewed PRs.

## Output

```markdown
## Technical debt triage: <scope> (<date>)
**Method:** 12-month hotspots, incident review, CI metrics, interviews with <n> engineers
**Register:** docs/tech-debt.md (14 items)

### Top items to schedule
1. TD-2 CI time (priority 4.2) - 3 days, saves ~16 dev-hours/month
2. TD-1 Pricing hotspot (3.6) - 2 weeks incremental
3. TD-3 Python 3.9 EOL (risk) - deadline-driven

### Accepted for now
- TD-9 Legacy admin UI - low churn, retiring Q3

### Measures of progress
- CI p50 under 12 min; pricing bugs per month; hotspot score of pricing.py
```

## Verification

- Every register row has location, evidence and an interest estimate with its assumption.
- The top items each have a definition of done that can be checked (a metric or a test).
- Rerunning the hotspot script after paydown shows the targeted files dropping in score.
