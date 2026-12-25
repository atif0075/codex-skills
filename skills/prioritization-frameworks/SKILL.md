---
name: prioritization-frameworks
description: Ranks product backlogs and initiative lists with the right scoring model - RICE, ICE, WSJF and cost of delay (CD3), Kano for feature categorization, and MoSCoW for fixed-scope releases - with calibrated scales, evidence for each estimate, sensitivity checks and a bundled script that scores a CSV. Use when asked to prioritize a backlog or feature requests, compare initiatives, run RICE or WSJF scoring, decide what to build next quarter, or explain why one item ranks above another.
license: MIT
---

# Prioritization frameworks

A ranking is done well when each score rests on stated evidence, scales mean the same
thing across items, the top of the list survives reasonable changes to uncertain inputs,
and the final order is a decision the owner can defend, not a number they hide behind.

## Pick the framework

| Situation | Use | Why |
|---|---|---|
| Product backlog, items with measurable reach | RICE | Separates audience size from per-user impact; confidence penalizes guesses |
| Early ideas, growth experiments, little data | ICE | Fast, 1-10 scales; good for weekly experiment triage |
| Items with deadlines, decaying value, or large size differences | WSJF / cost of delay | Rewards urgency and small batch size |
| Deciding which features delight vs are expected | Kano | Categorizes, does not rank; run before scoring |
| Fixed date, must agree scope for one release | MoSCoW | Negotiates scope; useless for ordering a long backlog |

Default to RICE for a typical SaaS backlog. Use one framework per list; mixing scores
from different models is meaningless.

## RICE

`score = Reach x Impact x Confidence / Effort`

| Input | Definition | Scale |
|---|---|---|
| Reach | Users or accounts affected per fixed period (e.g. per quarter) | Count from analytics, not a guess when data exists |
| Impact | Effect on the target metric per user reached | 3 massive, 2 high, 1 medium, 0.5 low, 0.25 minimal |
| Confidence | How well evidence supports reach and impact | 100% data-backed, 80% some evidence, 50% gut feel; below 50% means research first |
| Effort | Total person-months (or person-weeks) across all functions | Team estimate, never yours alone |

Fix the time period and effort unit for the whole list before scoring anything.

## ICE

`score = Impact x Confidence x Ease`, each 1-10. Write a one-line anchor for 1, 5 and
10 on each scale before scoring ("Ease 10 = one engineer, under a day") or scores drift
between items and people.

## WSJF and cost of delay

- SAFe-style WSJF: `(business value + time criticality + risk reduction / opportunity
  enablement) / job size`, each scored relative to the other items, usually on a
  Fibonacci-like scale (1, 2, 3, 5, 8, 13, 20). Score one column at a time across all
  items, with the smallest item set to 1.
- CD3 (cost of delay divided by duration) when money can be estimated: cost of delay in
  currency per week, duration in weeks. An item losing 20k/week that takes 2 weeks
  (10k per week of work) beats one losing 50k/week that takes 10 weeks (5k).
- Call out urgency profiles: fixed date (regulatory, event), decaying (competitive
  window), standard, and intangible (platform health). Fixed-date items with real
  penalties are scheduled, not scored.

## Kano

Classify features with the paired question survey: "How would you feel if the product
had X?" and "...did not have X?", each answered Like / Expect / Neutral / Tolerate /
Dislike. Map answer pairs to Must-be, Performance, Attractive, Indifferent or Reverse.
Need roughly 20-30 respondents per segment for a stable read. Use the result to make
sure Must-be gaps are fixed first, then score Performance and Attractive items with
RICE. Survey design details: `$survey-design`.

## MoSCoW

For one release with a fixed date. Cap Must at about 60% of the estimated effort so
Should and Could absorb overruns. "Won't (this time)" must be written down and shown to
stakeholders.

## Workflow

```
- [ ] 1. Get the list, the goal or metric it should move, and the time horizon
- [ ] 2. Pick the framework (table above); confirm with the user if unclear
- [ ] 3. Fix scales, period and units; write anchors
- [ ] 4. Fill inputs with an evidence note per cell; mark guesses
- [ ] 5. Ask the team for effort/job size; never invent engineering estimates
- [ ] 6. Score with scripts/score_backlog.py
- [ ] 7. Run the sensitivity check; flag ties
- [ ] 8. Write the ranked list with rationale and the decision owner's overrides
```

## Scoring script

`scripts/score_backlog.py` scores a CSV and prints a ranked table, flags items within
10% of the top score as ties, and validates ranges (RICE impact values, 1-10 ICE scales,
positive effort):

```bash
python3 scripts/score_backlog.py backlog.csv --method rice --out ranked.csv
python3 scripts/score_backlog.py experiments.csv --method ice
python3 scripts/score_backlog.py epics.csv --method wsjf
```

Columns: `item,reach,impact,confidence,effort` (RICE; confidence as 0-1 or percent),
`item,impact,confidence,ease` (ICE), or
`item,business_value,time_criticality,risk_reduction,job_size` (WSJF). Extra columns
such as `evidence` pass through to the output CSV.

## Sensitivity check

For each of the top five items, halve its least-certain input (usually reach or
confidence) and re-score. If the item drops out of the top five, its rank depends on a
guess: label it "rank sensitive - validate X first" and propose the cheapest test
(`$product-discovery`). Items within 10% of each other are ties; break ties on strategy
fit or dependencies, and say so.

## Output template

```markdown
## Prioritized backlog - <scope>, <framework>, period <Q>
Goal: <metric this list should move>

| Rank | Item | Score | Key evidence | Sensitive? |
|---|---|---|---|---|
| 1 | Slack invites | 640 | 1,200 workspaces/qtr hit invite step (funnel) | No |

Ties and judgement calls:
- <item A> vs <item B>: tied; chose A because <reason>
Overrides by owner:
- <item> moved from 6 to 2 because <contract / strategic reason>
Needs evidence before scoring:
- <item>: confidence < 50%; run <test>
```

## Gotchas

- Scores are inputs to a decision, not the decision. Record overrides openly rather than
  tweaking numbers until the desired order appears.
- Reach inflation: "all users" is rarely true. Use the users who hit the relevant flow.
- Effort from product alone is always low. Include design, QA, data, docs and rollout.
- Re-scoring the same list weekly creates churn. Re-score when evidence changes.
- Bugs, compliance work and incidents bypass the model; schedule them by severity.
- Do not compare RICE scores across teams with different reach units.

## Verification

Run the script without errors; confirm every cell has an evidence note or a "guess"
mark; confirm effort values came from the team; and confirm the top items survive the
sensitivity check or are labelled sensitive. Re-read the final list against the stated
goal: if the top item would not move that metric, the inputs or the goal are wrong.
