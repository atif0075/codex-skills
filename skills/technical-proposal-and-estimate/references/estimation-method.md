# Estimation method

Read before Phase 4. This explains what `scripts/estimate.py` computes and how to get inputs
worth computing.

## Decomposition

- Break work down by deliverable, then by task. A task is estimable when the person doing it
  can describe the steps.
- Target: likely value at most about 10 person-days per task (the script's default warning
  threshold). Above that, unknowns hide inside.
- Every task has a "done" definition (merged, tested, deployed to staging, documented).
- Cross-cutting work belongs in the WBS as explicit tasks:

| Often forgotten | Typical way to estimate |
|---|---|
| Project setup: repos, CI, environments, secrets | Its own task |
| Code review and QA | Per feature task, or a QA task per phase |
| Automated tests | Inside each feature task's range, stated in notes |
| Project management, ceremonies, client meetings | A task per phase sized from meeting cadence |
| Documentation and handover | Its own task |
| Security review, accessibility pass | Own tasks if in scope |
| Data migration rehearsal(s) and cutover | Own tasks; rehearsals are usually 2+ |
| Hypercare after launch | Fixed duration task |

## Three-point elicitation

Ask the person who will do the work, task by task:

1. "If everything goes right and there are no surprises, how long?" -> optimistic (O)
2. "What do you actually expect?" -> likely (M)
3. "If the things you are worried about happen, but nothing catastrophic, how long?" ->
   pessimistic (P)

Then ask "what would make it take P?" and write the answer in the notes column; it is often a
risk for the register or a discovery question.

Calibration signals:

| Signal | Likely problem |
|---|---|
| P only slightly above M on unfamiliar work | Anchoring; ask about specific failure modes |
| P more than 4x O | Task is really several tasks, or needs a spike |
| All tasks have the same ratio (e.g. P = 2M) | Ranges were formula-filled, not elicited |
| O = M = P | Only valid for fixed-duration items |

Where historical data exists (past sprints, past similar projects in the user's own tracker),
compare: if past tasks of this kind landed at 1.5x their estimates, say so and widen ranges.
Use only the user's own data; do not cite industry statistics as if they apply.

## PERT

For each task:

- mean = (O + 4M + P) / 6
- standard deviation = (P - O) / 6

Totals: means add; variances (sd squared) add if tasks are independent. The PERT total mean is
always at or above the sum of likely values when distributions are right-skewed (P - M > M - O),
which is the common case.

## Monte Carlo

The script samples each task from a beta-PERT distribution with shape parameters
alpha = 1 + 4(M - O)/(P - O) and beta = 1 + 4(P - M)/(P - O), scaled to [O, P]. It sums the
samples per run, adds sampled risk impacts (each risk fires with its probability, impact
uniform between low and high), repeats `--runs` times, and reports percentiles.

- P50: half the simulated outcomes are at or below this.
- P80 / P90: 80% / 90% of simulated outcomes are at or below.

These are statements about the model, which is only as good as its inputs. Say "on the
modelled tasks and risks", not "guaranteed".

### Correlation

Independent sampling lets one task's overrun cancel another's underrun, which narrows the
total. In real projects overruns cluster: the same team, the same unfamiliar codebase, the
same slow client approvals. `--correlation c` adds a shared standard-normal factor to every
run, shifting every task by c x factor x (P - O)/6, clipped to [O, P]. With c = 0 tasks are
independent. 0.2-0.4 is a sensible default for one team; state the value in the proposal.

### Reproducibility

The simulation is seeded (`--seed`, default 7). Record seed, runs and correlation with the
output so a reviewer gets identical numbers.

## Risk register inputs

- Probability: chance the risk materialises during this project (0-1). Base it on evidence:
  "the vendor's sandbox has been down twice this month", "the client said approvals take 2-6
  weeks".
- Impact range: extra effort if it fires, low and high.
- Do not double count: if a task's pessimistic value already covers the risk, leave the risk
  out of the register or narrow the task's P.

## Effort to calendar time

calendar weeks = effort person-days / (people x 5 x focus factor)

Focus factor is the share of a working day spent on project tasks after meetings, support,
reviews of other work and context switches. Ask the user for their team's real value; 0.6-0.8
is a common planning range for a dedicated team, lower for people shared across projects.
State the factor used. Add explicit calendar gaps for client approvals, holidays and
procurement lead times; they are not effort.

Adding people: new people need ramp-up and add coordination overhead. If the plan adds people
mid-project, add onboarding tasks to the WBS rather than assuming linear speed-up.

## Presenting the numbers

Client-facing text:

> Estimated effort for Option B is 70 to 85 person-days (P50 to P80 on the modelled tasks and
> risks). At the planned team of three engineers this is 6 to 8 weeks of build, plus calendar
> time for your approvals at the two milestones.

Appendix: full WBS, script output, command line, assumptions.

Round in client text (to half-weeks or 5-day blocks). Keep exact figures in the appendix.
