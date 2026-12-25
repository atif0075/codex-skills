# Confounders and validation for activation metrics

An aha candidate is a hypothesis: "if more new accounts did X N times in D days, more
would retain." The scan shows association. These notes are for deciding whether the
association is likely to survive being pushed on.

## Why the crude lift lies

Retention lift for a behaviour = P(retained | did X) / P(retained | did not). Several
forces inflate it without X causing anything:

1. **Engagement.** Users with more motivation do every action more and retain more.
   Any frequent action shows lift. The scanner's `adj_lift` stratifies by tercile of
   total early events and computes a Mantel-Haenszel risk ratio: within users of
   similar overall activity, do doers still retain better? If `lift` is 2.0 and
   `adj_lift` is 1.05, X is a marker of engagement, not a lever.
2. **Selection by channel or plan.** Users from a partner integration or a sales-led
   trial behave differently from self-serve signups. Stratify with `--segment`.
   If lift exists in one stratum only, the definition may need to be per segment.
3. **Reverse causation.** Actions that follow a decision to stay (adding billing,
   inviting the finance team, buying seats) predict retention because the decision
   came first. Tell-tale: the action clusters at the end of the window and among users
   who already did the real value action.
4. **Outcome leakage.** If the retention definition is "did any core action in week 4"
   and the candidate is a core action that recurs, part of the lift is just repetition.
   Prefer retention definitions based on a different signal, or use a later window.
5. **Survivorship.** Users who churned on day 1 cannot do anything on day 5. Short
   activation windows (1-3 days) reduce this; long ones exaggerate lift for anything
   that takes time.
6. **Censoring.** Users whose retention window has not elapsed look like churners.
   The script excludes them; double-check the count it prints.

## Reading the adjustment

| lift | adj_lift | Interpretation |
|---|---|---|
| High | High (close to lift) | Independent of general activity. Strong candidate. |
| High | Moderate (1.2-1.5) | Partly activity. Still useful if coverage is mid-range. |
| High | ~1.0 | Activity marker. Reject as target; keep as a health signal. |
| ~1.0 | ~1.0 | Unrelated. |
| Low | > lift | Rare: the behaviour helps low-activity users. Look at strata individually. |

Mantel-Haenszel combines strata with weights proportional to their size; strata where
everyone or no one did X carry no information and are skipped. With many segment
columns, strata get thin; keep to one or two segment columns at a time.

## Stability tests

- **Second cohort.** Run the same parameters on a non-overlapping signup range.
  A candidate should keep its rank group and its `adj_lift` within roughly a third.
- **Bootstrap (optional).** Resample users with replacement 200 times and recompute
  lift for the shortlisted rows; report the 2.5th-97.5th percentile spread. A small
  script: sample `user_id`s from `users.csv`, write temp files, re-run the scanner with
  `--json-out`, collect the row. Costly on big cohorts; use a 20k-user sample.
- **Window sensitivity.** Shift the retention window (day 21-28, day 35-42). The
  ranking should not flip.

## Threshold choice

Retention tends to rise with frequency and then plateau. The useful threshold is just
before the plateau: beyond it you require more effort for little additional retention,
and coverage drops. The `overlap` (Jaccard) metric peaks near where the doer group and
the retained group coincide most, which is a good default cut. Report the dose curve
(threshold vs ret_did and coverage) so readers can see the plateau.

## Proving causality

Only an intervention shows that pushing users toward X increases retention.

**A/B test on onboarding.** Randomise at the analysis grain. Primary metric: retention
at the agreed window. Secondary: activation rate under the new definition. Guardrails:
signup completion, support tickets, unsubscribe rate for lifecycle email. If activation
rises and retention does not, the behaviour is not causal (or the change gamed it).

**Encouragement design.** When you cannot force the behaviour, randomise a nudge (email,
in-app prompt). Treatment effect on retention divided by treatment effect on activation
gives the instrumental-variable estimate of the effect of activation on retention for
users who respond to the nudge (compliers). Needs a strong first stage: if the nudge
barely changes activation, the ratio is unstable; report it as inconclusive.

**Holdout.** Keep a random 5-10% on the old flow for the full retention window. Slower
but works with low traffic and when the team will ship regardless.

Pre-register before launch: hypothesis, unit, primary metric and window, minimum effect
of interest, sample size, duration, and what decision each outcome leads to. For
analysis mechanics (SRM, z-tests, CIs), use `$ab-test-analysis`.

## Wording in the report

- "Accounts that invited a teammate in week 1 retained at 41% vs 18% (adjusted ratio
  1.9 within activity terciles, cohort Jan-Mar 2026, n = 4,812)." - fine, measured.
- "Inviting a teammate doubles retention." - not supported until the experiment reads out.
- Goals ("raise activation from 22% to 30%") are labelled goals, with the basis
  (e.g. the gap closed by removing the largest funnel drop).
