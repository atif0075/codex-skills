# Estimating interest, risk and cost of delay

All numbers in this file's method are estimates. The skill's honesty rule is that each
one carries a range and a basis sentence, so a reader can disagree with the basis
rather than with a mystery number.

## Units

Use engineer-hours per month for interest and risk, and engineer-days for effort. Convert
days to hours with the team's focused hours per day (the script default is 6; ask the team).
Convert to money only with a loaded hourly rate the user provides.

## Interest: the recurring cost

Interest is extra work caused by the debt each month. Measure a proxy, then attribute a
share of it to the debt with a stated assumption.

| Interest source | Measurable proxy | How to get it |
|---|---|---|
| Slower changes in an area | Median time-to-merge or cycle time for PRs touching the area vs elsewhere | `gh pr list --json createdAt,mergedAt,files` (see SKILL.md Phase 3) |
| More rework | Fix-commit ratio in the area vs repo average | `scripts/hotspots.py` area table |
| Review drag | Review rounds or comments per PR in the area | `gh pr view <n> --json reviews,comments` over a sample |
| Waiting on CI | Minutes per CI run x runs per month x share of time a developer is blocked | CI history |
| Manual toil | Minutes per occurrence x occurrences per month | Runbooks, on-call logs, ticket counts |
| Onboarding drag | Extra ramp-up days for new joiners in the area | Ask the last 2-3 joiners; small sample, say so |

Worked example (illustrative only, numbers are not from any real team):

- PRs touching `billing/`: 9 per month, median 3.1 days to merge; elsewhere 1.2 days.
- Assume 40-70% of the gap is caused by the debt (rest is domain complexity that would
  remain after paydown). Assume 1.5 focused hours lost per extra day of an open PR
  (context switches, rebases, re-reviews).
- Interest = 9 x (3.1 - 1.2) x [0.4, 0.7] x 1.5 = about 10 to 18 hours/month.

Write the basis in one sentence in the item: "9 PRs/mo, +1.9 days median, 40-70%
attributable, 1.5 h per extra day (team estimate)".

## Risk: expected cost of bad events

risk_h = probability per month x impact hours.

- Probability: from history when possible (incidents traced to this component in the
  last 12 months / 12). With no history, use a coarse scale agreed with the owner
  (rare = 1 per 2 years, possible = 1 per year, likely = 1 per quarter) and say so.
- Impact: hours of incident response + recovery + follow-up work from past postmortems.
  For security or data-loss exposure, do not convert to hours alone; also mark the item
  with a risk flag in the writeup so leadership sees it qualitatively.

## Effort: cost of paying down

- Owners estimate low/high engineer-days. Break items larger than about 20 days into parts.
- Include the test work needed to change the code safely; most debt paydown is
  50% characterization tests in untested areas.
- Record the confidence: if the team has never done this kind of work, widen the range.

## Cost of delay and CD3

- CoD per month = midpoint(interest) + risk_h.
- CD3 = CoD / effort (days). Higher is better to do first.
- Urgency profile: if a deadline exists (runtime EOL, vendor contract, regulation date),
  CoD jumps after it. The script pulls items with a deadline inside the horizon to the front.

## Sensitivity check

Before presenting, recompute the top 5 using low ends only and high ends only (edit the
CSV copy and re-run `ledger.py`). If the top 5 changes membership under either extreme,
say so in the brief: the ranking depends on assumptions that need validating, and name
which assumption.

## What not to do

- Do not cite generic industry percentages ("developers waste X% of time on debt") as
  if they applied here. Measure locally or state an assumption.
- Do not add interest from overlapping items twice. If TD-2 and TD-5 both claim the same
  slow CI, assign the interest to one and reference it from the other.
