---
name: technical-proposal-and-estimate
description: Writes a client-ready technical proposal with an honest, defensible estimate - runs structured discovery (questions to ask, assumptions to confirm), fixes scope and explicit non-goals, compares two or three architecture options with trade-offs, builds a work breakdown down to estimable tasks, estimates each with optimistic/likely/pessimistic values, rolls them up with PERT and Monte Carlo to P50/P80/P90 ranges, adds a risk register with probabilities and impact, and lists every assumption the price depends on. Use when a client, prospect or internal stakeholder asks "how long will this take", "what will it cost", "send us a proposal / SOW / quote", when responding to an RFP's technical section, or when an existing estimate needs a sanity check before it is sent.
license: MIT
---

# Technical Proposal & Estimate

Done well means: the client can read the proposal and know exactly what they get, what they
do not get, which option is recommended and why, and what the work will most likely cost
with an honest range and the confidence attached to it. Every number traces to a task in
the work breakdown, every task has three-point estimates from someone who understands it,
the range comes from a simulation you ran (not from a gut multiplier), and every assumption
that would change the price is written down so a change request has something to point at.
The work ends with the proposal written from `templates/report.md` and the estimate basis
appended as evidence.

This skill produces an engineering estimate and a draft proposal. Commercial terms (price,
payment schedule, liability, IP, warranty) are the user's business decisions; contract
language needs their legal review.

## Before you start

| Input | Why | If missing |
|---|---|---|
| The ask: RFP, email thread, call notes, or a one-paragraph brief | Defines the problem | Ask for it verbatim; do not paraphrase from memory |
| Access to existing code or systems, if the work touches them | Brownfield estimates without reading code are guesses | Mark integration tasks as high-uncertainty and add a discovery phase |
| Who will do the work (team size, seniority, availability) | Effort to calendar time conversion | Estimate in ideal person-days and state that calendar is TBD |
| Engagement model: fixed price, time and materials, capped T&M, phased | Decides how much contingency belongs in the price | Ask; default to presenting effort ranges without a single price |
| Rate card or internal cost per day | Turns effort into money | Present effort only |
| Deadline or budget the client already mentioned | Anchors scope trade-offs | Ask; do not let it silently shape estimates |

Hard stops (ask the user, wait for an explicit answer):

- Sending anything to the client. You draft; the user sends.
- Committing to a fixed price or a date. Present ranges with confidence levels; the user
  chooses what to commit to.
- Reducing an estimate because the client's budget is lower. Change scope, not the numbers.
  If the user asks you to cut estimates without cutting scope, say what risk that creates and
  record their decision in the assumptions.
- Naming third-party products, licences or cloud costs as fixed prices. Quote list prices
  only with a source link and date, labelled as subject to change.

## Phase 1: Discover

Read the ask twice. Then build the discovery question list from
`references/discovery-and-scope.md`, which groups questions by area (goals, users, data,
integrations, non-functional requirements, environments, constraints, acceptance and
handover). Pick the ones whose answers would change the estimate by more than a few days;
skip the rest.

```
- [ ] Restate the problem in two sentences the client would agree with
- [ ] List what is known, what is assumed, and what is unknown (three columns)
- [ ] Draft discovery questions, max 15, each tagged with what it changes in the estimate
- [ ] If code access exists: map the systems the work touches (below)
- [ ] Ask the user which questions they can answer now and which go to the client
```

Brownfield reconnaissance when there is code:

```bash
git log --since="12 months ago" --format='%an' | sort | uniq -c | sort -rn | head   # who knows this code
cloc . --exclude-dir=node_modules,vendor,dist 2>/dev/null || tokei .                  # size by language
rg -n --no-heading -i 'TODO|FIXME|HACK|XXX' | wc -l                                    # known debt signals
ls .github/workflows/ 2>/dev/null; ls -a | rg -i 'docker|compose|terraform|helm'      # how it ships
```

Note test coverage, CI state, deploy method and the integration points (each external API is a
risk line later). If it is large or unfamiliar, `$codebase-onboarding` can produce a map faster.

Exit gate: you have a known/assumed/unknown table and the user has seen the discovery
questions. Unknowns that remain become assumptions (Phase 2) or risks (Phase 5), never silent
optimism.

## Phase 2: Scope and non-goals

Write scope as outcomes the client can verify, not activities:

| Weak | Strong |
|---|---|
| "Build the admin dashboard" | "Admins can search users by email, suspend and reinstate accounts, and export the user list as CSV" |
| "Integrate with Stripe" | "Customers can subscribe to one of three monthly plans with card payment via Stripe Checkout; failed renewals trigger an email and a 7-day grace period" |
| "Performance optimisation" | "Product listing API p95 under 300 ms at 50 requests/second on the staging dataset" |

Non-goals are as important as scope. Write at least five, specific enough to settle an
argument later: "No native mobile apps", "No migration of data older than 2022", "Single
language (English)", "No SSO beyond Google Workspace", "Client provides production hosting
account and pays cloud costs directly".

Assumptions list. Every assumption names what happens if it is false:

| # | Assumption | If false |
|---|---|---|
| A1 | Client's API documentation for the order system is accurate | Integration tasks move to pessimistic; change request |
| A2 | One product owner available 3 hours/week with 2-business-day turnaround on questions | Schedule extends; idle time billed under T&M |
| A3 | Designs delivered as Figma files before build starts | Add design work package |

Acceptance: how each scope item is accepted (demo, test, metric), and the acceptance window.

Exit gate: scope items are verifiable, non-goals are written, and every unknown from Phase 1
is either a question, an assumption, or a risk.

## Phase 3: Architecture options

Present two or three real options, not a strawman and a favourite. For each:

```markdown
### Option B: Managed Postgres + server-rendered app on a PaaS
- Summary: one paragraph, the shape of the system
- Fits when: ...
- Trade-offs: cost profile, operational burden, lock-in, team skill fit, time to first release
- Main risks: ...
- Effort delta vs Option A: from the WBS (Phase 4), not a guess
```

Comparison table with criteria the client cares about (weight them only if the client gave
weights): time to first release, total effort range, run cost order of magnitude, operational
burden, fit with client team skills, future flexibility. Recommend one and say why in two or
three sentences. If an option needs a spike to decide (an unproven library, a vendor API
nobody has used), put the spike in the plan as a first, time-boxed task with a decision date.

Draw the recommended architecture as a diagram the client can read (Mermaid renders in most
proposal tools that accept markdown; otherwise export an image):

```mermaid
flowchart LR
  U[Users] --> W[Web app]
  W --> API[API service]
  API --> DB[(Postgres)]
  API --> Q[[Job queue]]
  Q --> WK[Workers] --> EXT[Client order system]
```

Exit gate: the user agrees which option the estimate is for (estimate the alternatives only
if the proposal will price them).

## Phase 4: Work breakdown and three-point estimates

Read `references/estimation-method.md` before estimating. It covers decomposition rules,
three-point elicitation, the PERT and Monte Carlo maths the script uses, correlation, and how
to convert effort to calendar time.

Build `wbs.csv`:

```csv
id,task,phase,optimistic,likely,pessimistic,notes
1.1,Discovery workshops and backlog refinement,Discovery,3,4,6,
2.1,Auth: email login + Google OAuth,Build,3,4,8,uses existing auth library
2.2,Stripe Checkout subscriptions + webhooks,Build,4,6,11,A1
2.3,Order sync worker (client API),Build,5,8,18,API undocumented in parts
4.1,Load test and fixes to p95 target,Hardening,2,4,9,
5.1,Production cutover and hypercare (2 weeks),Launch,3,5,8,
```

Rules that keep it honest:

- Decompose until each task's likely value is at most about 10 person-days. Larger tasks hide
  unknowns; the script warns above `--max-task`.
- Include the work people forget: environments and CI, code review, QA and test writing,
  documentation and handover, project management and meetings, security review, data
  migration rehearsal, cutover, hypercare. Put them in the WBS as tasks, not as a
  percentage added at the end.
- Optimistic means "everything goes right and we already know how" (roughly a 1-in-10 good
  case), pessimistic means "the things we fear happen but no catastrophe" (roughly a
  1-in-10 bad case). Ask the person who will do the work.
- Never set O = M = P unless the task is genuinely fixed (a licence purchase, a fixed-length
  hypercare period).

Build `risks.csv` from the unknowns and the Phase 3 risks:

```csv
id,risk,probability,impact_low,impact_high
R1,Client order API behaves differently from docs,0.4,3,10
R2,SSO provider approval takes longer than 2 weeks,0.2,0,5
R3,Data quality issues found in migration rehearsal,0.3,2,8
```

Probability and impact are judgements; write the basis next to each in the proposal's risk
register (for example "the API docs are dated 2021 and the client says the system changed").

Run the roll-up:

```bash
python3 scripts/estimate.py wbs.csv --risks risks.csv --runs 20000 --seed 7 \
  --correlation 0.3 --rate 950 --currency USD --json out/estimate.json > out/estimate.md
```

Read the output critically:

| Output | What to do with it |
|---|---|
| "Probability the total finishes at or under the sum of likely" is low (often 10-30%) | Normal. This is why quoting the sum of likely values loses money. Show it to the user |
| One task holds a large share of variance | Spike it first, or split it, or make it a separately priced phase |
| Data-quality warnings | Fix the WBS (decompose, ask for real ranges) and re-run |
| P90 far above P50 | The project has real uncertainty; consider a paid discovery phase before a fixed price |

`--correlation` (0 to 1) models the fact that overruns cluster (same team, same unknowns).
0 understates spread; 0.2-0.4 is a reasonable default for one team on one codebase. State the
value used. The simulation is seeded so the numbers are reproducible; record the seed.

Exit gate: no data-quality warnings remain that you have not explained, and the user has seen
P50/P80/P90 with and without risks.

## Phase 5: Plan, price and risk register

Convert effort to schedule: effort / (people x focus factor) with the focus factor stated
(see the reference). Show phases with milestones and what is demoed at each. Do not compress
a schedule by adding people late; note the ramp-up cost if the plan does.

Pricing presentation by engagement model:

| Model | Show | Contingency |
|---|---|---|
| Time and materials | Effort range P50-P80 and the rate; monthly burn | None in price; risks listed |
| Capped T&M | P50 estimate, cap at P80 or P90 | Between estimate and cap |
| Fixed price | One price, usually at P80-P90 of tasks + risks, with tight scope and assumptions | Built in; say so |
| Phased | Fixed price for discovery, range for build, re-estimate after discovery | Re-estimate is the contingency |

Which percentile to price at is the user's commercial decision. Give them the table and the
consequence of each choice ("pricing at P50 means roughly a coin-flip chance of overrun on
the modelled tasks and risks").

Risk register in the proposal: id, description, probability, impact range, mitigation, owner
(client or supplier). Risks the client owns (their API, their approvals, their data) are
labelled clearly.

## Phase 6: Proof and write-up

Fill `templates/report.md` (the proposal). Append the estimate basis: the WBS table, the
script output (`out/estimate.md`), the command line with seed and correlation, and the
assumptions. Anyone reviewing the proposal must be able to rerun the estimate and get the
same numbers.

Self-review before handing to the user:

```
- [ ] Every scope item is verifiable; at least five non-goals
- [ ] Every price or duration in the text matches the script output
- [ ] Every risk with a client owner is labelled
- [ ] Every assumption says what happens if false
- [ ] No invented case studies, client names, or "we've done this 50 times" claims
- [ ] Option comparison is fair; recommendation has a reason
- [ ] Ranges labelled with their percentile, and the percentile explained in one sentence
```

## Pitfalls

- **Quoting the sum of likely values.** It is usually well below the median because task
  distributions are right-skewed. The script prints how unlikely it is; use that.
- **Padding by percentage.** "Add 20%" hides where the risk is. Put risks in the register
  with probabilities; put forgotten work in the WBS.
- **Estimating what you have not read.** Brownfield integrations estimated without opening
  the code or the API docs are the biggest source of overruns. Spike or mark high
  uncertainty.
- **Scope written as activities.** "Build X" invites endless additions. Write verifiable
  outcomes and acceptance criteria.
- **Effort reported as calendar time.** Ten person-days is not two weeks for one person
  after meetings, reviews and context switches. Convert explicitly.
- **Letting the budget set the estimate.** Change scope to fit a budget; never change
  numbers to fit it.
- **One-option proposals.** Clients compare anyway. Offering a smaller phase-one option often
  wins more trust than a single big number.
- **False precision.** "47.3 days" implies certainty you do not have. Round ranges to a
  sensible unit (half-weeks or weeks) in the client-facing text; keep exact numbers in the
  appendix.
