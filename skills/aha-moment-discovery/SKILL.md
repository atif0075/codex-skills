---
name: aha-moment-discovery
description: Finds the activation behaviour that actually predicts retention in a product - builds a clean signup cohort from event data, scans every candidate behaviour and frequency threshold for retention lift, checks each against confounders (general activity, channel, plan, censoring, reverse causation), picks one threshold with a defensible rationale, and writes an onboarding redesign brief aimed at that behaviour plus a validation experiment. Use when someone asks "what is our aha moment", "what should activation mean", "which early actions predict retention", "why do new users churn in week one", wants a north-star activation metric, or is about to redesign onboarding without knowing what it should drive.
license: MIT
---

# Aha Moment Discovery

Done well means: there is one written activation definition of the form "a new account
does **X at least N times within D days of signup**", backed by a table showing its
retention lift both raw and after adjusting for general activity and acquisition mix,
computed only on users whose retention window had fully elapsed; the alternatives that
were rejected are listed with the reason; the onboarding brief targets that behaviour
with specific changes; and a holdout or A/B design exists to prove the link is causal
rather than correlational. Every number in the final report was computed in this
engagement from the user's data, and the report says which query produced it.

A correlation scan alone is not an aha moment. The deliverable is a definition the team
can instrument, chart weekly and move with product changes, plus the experiment that
will confirm it moves retention when you push on it.

## Before you start

Ask for, or locate in the repo:

| Input | Why | If missing |
|---|---|---|
| Read access to event data (warehouse, PostHog, Amplitude, Mixpanel export, or app DB) | Candidates come from behaviour | Use app DB tables as proxy events (rows created per user) |
| Signup timestamp per account and the unit that retains (user, workspace, org) | Defines the cohort and grain | Ask; do not guess B2B vs B2C grain |
| What "retained" means commercially (active in week 4? paid at day 30? renewed?) | The target variable | Propose week-4 activity, confirm with the user |
| Acquisition channel, plan, platform per account | Confounder strata | Run without, flag the gap in the report |
| Known tracking changes and outages in the window | Avoid fake effects | Ask; check `git log` on tracking code |
| The current onboarding flow (screens, emails, code paths) | The brief must be concrete | Read the code under `onboarding/`, `signup/`, routes |

Hard stops that need explicit user confirmation:

- Running queries against a production OLTP database (use a replica or warehouse; ask).
- Exporting row-level user data out of the warehouse to local CSV. Hash `user_id` with a
  salt before export and never export emails, names or IP addresses. If the data is
  regulated (health, children, EU personal data without a basis), stop and ask.
- Shipping any onboarding change. This skill produces a brief and an experiment design;
  implementation is a separate, reviewed change.

Fix the analysis grain now and write it down: "unit = workspace, signup = workspace
created_at, retained = any member performed a core action between day 28 and day 35".
Mixing user-level behaviour with workspace-level retention is the commonest silent error.

## Phase 1 - Discover the event landscape

```
- [ ] 1.1 List event names with volume and first/last seen dates
- [ ] 1.2 Mark events that ARE retention (session_started, app_opened, page_viewed)
- [ ] 1.3 Mark events that are system-generated (emails sent, jobs run) - not behaviour
- [ ] 1.4 Find tracking breaks: events that start, stop or change volume abruptly
- [ ] 1.5 Agree the retention definition and windows with the user
```

Inventory query (warehouse; adapt table and column names):

```sql
SELECT event,
       COUNT(*)                         AS events,
       COUNT(DISTINCT user_id)          AS users,
       MIN(timestamp)                   AS first_seen,
       MAX(timestamp)                   AS last_seen
FROM analytics.events
WHERE timestamp >= CURRENT_DATE - INTERVAL '180 days'
GROUP BY event
ORDER BY users DESC;
```

Then a weekly volume check for the top 40 events, looking for cliffs:

```sql
SELECT DATE_TRUNC('week', timestamp) AS wk, event, COUNT(*) AS n
FROM analytics.events
WHERE event IN (/* top 40 */)
GROUP BY 1, 2
ORDER BY 2, 1;
```

An event that appears or vanishes mid-window gets its cohort range restricted to the
period where it was tracked, or it is dropped. Note every such decision for the report.

Classify candidates into three buckets and keep the list in the working notes:

| Bucket | Examples | Treatment |
|---|---|---|
| Value behaviours (the user got something) | `report_shared`, `integration_connected`, `member_invited`, `first_deploy_succeeded` | Primary candidates |
| Setup behaviours (necessary, not valuable) | `profile_completed`, `password_set`, `tour_finished` | Test, expect weak adjusted lift |
| Activity proxies | `session_started`, `page_viewed`, `app_opened` | Exclude via `--exclude`; they are the outcome in disguise |

If the product has fewer than ~10 meaningful value events, check whether tracking is
too thin before going on. Missing instrumentation is a finding; hand the fix to
`$analytics-tracking-plan` and continue with what exists.

Exit gate: do not continue until the retention definition, analysis grain, cohort date
range and excluded events are written down and confirmed by the user.

## Phase 2 - Build the cohort extract

Read `references/cohort-extract-sql.md` now. It has warehouse SQL for Postgres,
BigQuery and Snowflake plus PostHog HogQL and Amplitude/Mixpanel export notes, all
producing the same two files:

```
users.csv   user_id, signup_at, channel, plan, platform     (one row per unit)
events.csv  user_id, event, timestamp                        (activation window AND retention window only)
```

Rules for the extract:

1. Cohort = units that signed up in a range ending at least `ret_end` days before the
   data cut-off. The script enforces this again, but exclude them in SQL too so the
   file is smaller and the denominator is obvious.
2. Remove internal, test and bot accounts (company email domains, `is_internal`,
   seeded demo workspaces). Count how many you removed.
3. For B2B, roll user events up to the workspace: `user_id` in the export is the
   workspace id.
4. Pull events only from `[signup, signup + window_days)` and
   `[signup + ret_start, signup + ret_end)`. Nothing in between is needed.
5. Hash identifiers before the file leaves the warehouse:
   `TO_HEX(SHA256(CONCAT(user_id, '<salt>')))` in BigQuery, `encode(sha256(...), 'hex')`
   in Postgres.

Sanity checks before analysis:

```bash
wc -l users.csv events.csv
python3 - <<'EOF'
import csv, collections
u = {r["user_id"] for r in csv.DictReader(open("users.csv"))}
e = collections.Counter(r["user_id"] in u for r in csv.DictReader(open("events.csv")))
print("events with known user:", e[True], "orphans:", e[False])
EOF
```

Orphan events above a few percent mean an id mismatch (anonymous vs identified ids,
user vs workspace). Fix the join before going on.

Exit gate: cohort size, date range, exclusions and baseline retention rate are recorded.
If fewer than ~300 eligible units exist, tell the user the scan will be noisy and widen
the date range or shorten the retention window (e.g. day 14-21) with their agreement.

## Phase 3 - Scan candidates

Run the bundled scanner:

```bash
python3 scripts/aha_candidates.py \
  --users users.csv --events events.csv \
  --window-days 7 --ret-start 28 --ret-end 35 \
  --exclude session_started,page_viewed,app_opened \
  --thresholds 1,2,3,5,10 \
  --segment channel --segment plan \
  --min-doers 30 --top 30 \
  --csv-out scan.csv --json-out scan.json
```

What the columns mean and how to read them:

| Column | Meaning | Good sign |
|---|---|---|
| `coverage` | Share of cohort that did it | 15-70%: room to move people across the line |
| `ret_did` / `ret_not` | Retention of doers vs non-doers | Wide gap with non-overlapping CI |
| `lift` | Crude risk ratio | > 1.5 is interesting, not proof |
| `adj_lift` | Mantel-Haenszel ratio within activity terciles and segments | Stays well above 1.0 after adjustment |
| `recall` | Share of retained users who did it | High: the behaviour describes most retainers |
| `overlap` | Jaccard of doers and retainers | The threshold that maximises it is the natural cut |

The synthetic candidate `__active_days__` (distinct active days in the window) is a
benchmark. A real aha behaviour should beat it on `adj_lift`; if nothing does, the
honest finding is "habit frequency is the best predictor", and the brief targets return
visits rather than one feature.

Run the scan at least three ways and keep all outputs:

1. The agreed windows (primary).
2. A shorter activation window (e.g. 3 days) - aha moments that only work over 14 days
   are hard to design onboarding around.
3. A second, non-overlapping signup cohort (e.g. the previous quarter) - a candidate
   that wins in one cohort and not the other is noise or a seasonal artefact.

Exit gate: a shortlist of 2-4 behaviour/threshold pairs that rank in the top group in
both cohorts with `adj_lift` above ~1.3 and coverage under ~80%. If no candidate
qualifies, go to Phase 4 anyway with the best two and report the weak evidence plainly.

## Phase 4 - Confounder and causality checks

Read `references/confounders-and-validation.md` before judging the shortlist. For each
shortlisted candidate, complete this table in the working notes:

| Check | How | Fails when |
|---|---|---|
| General activity | `adj_lift` vs `lift` from the scan | Adjusted lift collapses toward 1.0 |
| Segment mix | Re-run with `--segment channel`, then `--segment plan` separately | Lift exists only in one channel or plan |
| Reverse causation | Does the behaviour mostly happen on the last days of the window, by users already committed (e.g. `billing_added`)? | It is a consequence of deciding to stay |
| Outcome leakage | Is the behaviour part of the retention definition? | Retained = "created a doc", candidate = "created doc" |
| Censoring | Script excludes users without a full window; confirm the count | Many recent signups were in the cohort |
| Stability | Same rank in the second cohort | Rank swaps or lift halves |
| Dose response | Does retention rise with threshold 1 -> 2 -> 3 -> 5? | Flat or erratic: the count is not the lever |
| Feasibility | Can onboarding realistically push more users to do it in D days? | It needs data or teammates the user lacks |

Dose response view for one candidate:

```bash
python3 scripts/aha_candidates.py --users users.csv --events events.csv \
  --thresholds 1,2,3,4,5,7,10,15 --min-doers 20 --top 200 --csv-out dose.csv
grep -E '^member_invited,' dose.csv
```

Exit gate: one primary candidate survives all checks, or you have written the reason
the best candidate is still the best choice despite a named weakness.

## Phase 5 - Choose the threshold

Pick N and D with this order of preference:

1. The threshold where `overlap` peaks, if `adj_lift` there is within ~10% of the best
   adjusted lift for that behaviour.
2. Otherwise the smallest N that captures most of the adjusted lift - lower thresholds
   are easier to design for and move.
3. Prefer a D that matches the real onboarding horizon (trial length, first billing
   date). A 7-day aha for a 14-day trial is fine; a 30-day aha for a 7-day trial is not.

Write the definition in this exact shape so it can go in a metrics catalogue:

```
Activated (v1): workspace performs member_invited >= 1 AND report_created >= 2
within 7 days of workspace_created.
Retention target: any member active (core events list) between day 28 and day 35.
Evidence: scan.csv rows N, M; cohort Jan 1 - Mar 31 2026; n = 4,812 eligible.
Owner: <name>.  Review date: <date + 1 quarter>.
```

Compound definitions (A and B) are allowed only if each part adds adjusted lift on its
own. Re-run the scan on a pre-computed compound event if needed: add a synthetic event
row per user who meets both, then scan again.

Exit gate: user agrees the definition. Record the alternatives you rejected and why.

## Phase 6 - Onboarding redesign brief

Map the current path from signup to the aha behaviour. Read the onboarding code and
emails; list each step with its funnel conversion from data:

```sql
-- share of the cohort reaching each step within 7 days (adapt step events)
SELECT
  COUNT(DISTINCT u.user_id)                                                     AS signed_up,
  COUNT(DISTINCT CASE WHEN e.event = 'workspace_named'  THEN u.user_id END)     AS step_1,
  COUNT(DISTINCT CASE WHEN e.event = 'project_created'  THEN u.user_id END)     AS step_2,
  COUNT(DISTINCT CASE WHEN e.event = 'member_invited'   THEN u.user_id END)     AS aha
FROM cohort u
LEFT JOIN analytics.events e
  ON e.user_id = u.user_id
 AND e.timestamp >= u.signup_at
 AND e.timestamp <  u.signup_at + INTERVAL '7 days';
```

The brief (section in `templates/report.md`) must contain:

- The target: activation rate today and the proposed goal, labelled as a goal, not a
  forecast.
- The biggest drop between signup and aha, with numbers.
- 3-6 specific changes, each tied to a step: remove a step, reorder (put the aha action
  before profile setup), add a template or sample data so the behaviour is possible on
  day one, a contextual prompt, a lifecycle email triggered on "did step 2, not aha by
  day 2". For empty-state and first-run patterns, hand off to `$onboarding-empty-states`.
- What NOT to do: forcing the behaviour (mandatory invite walls) inflates the metric and
  breaks its link to retention. Flag any change that games the definition.
- Instrumentation the changes need (events, properties) so the experiment can be read.

## Phase 7 - Validation experiment

Correlation picks the candidate; an experiment proves pushing on it moves retention.
Design one of:

| Design | When | Readout |
|---|---|---|
| A/B on the onboarding change, randomised at the analysis unit | Enough signups to power week-4 retention | Primary: retention; secondary: activation rate |
| Encouragement design (nudge vs no nudge) with instrumental-variable readout | Behaviour cannot be forced, only encouraged | Compare retention by arm, scale by activation difference |
| Staggered rollout with holdout (e.g. 10% kept on old flow for 6 weeks) | Low traffic, change ships anyway | Holdout vs treated retention |

Size it before committing. Retention is a slow metric; compute sample size for the
smallest retention change worth having:

```python
from math import ceil
from statistics import NormalDist
def n_per_arm(p0, p1, alpha=0.05, power=0.8):
    z = NormalDist().inv_cdf
    za, zb = z(1 - alpha / 2), z(power)
    pbar = (p0 + p1) / 2
    num = (za * (2 * pbar * (1 - pbar)) ** 0.5 + zb * (p0 * (1 - p0) + p1 * (1 - p1)) ** 0.5) ** 2
    return ceil(num / (p1 - p0) ** 2)
print(n_per_arm(0.30, 0.33))   # baseline 30% week-4 retention, +3 points
```

Put the per-arm n, the weekly signup volume and the resulting duration in the report.
If the duration exceeds a quarter, say so and recommend the holdout design. For the
readout itself hand off to `$ab-test-analysis` (SRM check first).

Pre-register: the hypothesis, primary metric, unit, duration, and the decision rule.
Write them into the report before launch.

## Phase 8 - Proof and report

Fill `templates/report.md`. Every number comes from a file produced in this run:

- Cohort table: eligible n, censored n, excluded internal accounts, baseline retention.
- Top candidates from `scan.csv` (primary cohort) and the second cohort side by side.
- Confounder table from Phase 4 with pass/fail per check.
- The chosen definition, alternatives rejected, reasons.
- Current activation rate under the new definition, by week for the last 8 weeks
  (so the team has a starting line).
- The onboarding brief and the experiment design with sample size and duration.
- Appendix: the exact queries and the script command lines used, with file names.

If the user wants activation tracked weekly, add the definition as a saved query or
insight in their analytics tool and link it; for PostHog setups see
`$posthog-analytics`.

## Pitfalls

- **Counting the outcome as the cause.** "Users who logged in 3 times retain" is a
  tautology. Exclude activity proxies and anything in the retention definition.
- **Right-censoring.** Including recent signups who have not had time to be retained
  biases every rate down and favours behaviours common among older cohorts.
- **Activity confounding.** Engaged users do everything more. Without the stratified
  `adj_lift` you will crown whatever is most frequent.
- **Grain mismatch.** User-level behaviour vs workspace-level retention inflates lift
  for any team behaviour (invites, comments).
- **Picking the highest lift with 2% coverage.** A behaviour almost nobody does cannot
  be the activation target for everyone; it is often a power-user marker.
- **Forcing the behaviour.** Mandatory steps raise the activation rate and destroy its
  predictive value. The validation experiment catches this; skipping it does not.
- **One cohort.** Without a second cohort you cannot tell a stable signal from noise.
- **Reporting estimates as results.** Goals and expected ranges in the brief must be
  labelled as goals with their basis; measured numbers come only from this run.
