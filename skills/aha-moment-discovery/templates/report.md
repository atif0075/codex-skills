# Aha Moment Discovery - Report

Product: <name>    Analysis unit: <user | workspace | org>    Prepared: <date>
Data source: <warehouse/tool, tables>    Data cut-off (as-of): <timestamp>

## 1. Definition (decision)

> Activated (v1): <unit> performs **<behaviour> >= <N>** within **<D> days** of <signup event>.
> Retained: <definition> between day <a> and day <b>.

Owner: <name>    Next review: <date>

## 2. Cohort

| Item | Value | Source |
|---|---|---|
| Signup range | <from - to> | <query file> |
| Eligible units (complete retention window) | <n> | scan.json `eligible_users` |
| Excluded as censored | <n> | scan.json `censored` |
| Excluded internal/test accounts | <n> | <query> |
| Baseline retention | <x%> | scan.json `baseline_retention` |
| Second cohort range / n / baseline | <...> | scan-cohort2.json |
| Tracking issues found and handling | <events dropped or range-restricted> | Phase 1 notes |

## 3. Top candidates

Primary cohort (`scan.csv`) vs second cohort (`scan-cohort2.csv`):

| Behaviour | N | Coverage | Ret did / not | Lift | Adj. lift | Overlap | Cohort 2 adj. lift |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Benchmark `__active_days__` best row: <values>

## 4. Confounder checks for the shortlist

| Check | <candidate A> | <candidate B> | Evidence |
|---|---|---|---|
| General activity (adj vs crude lift) | | | scan.csv rows |
| Channel / plan strata | | | command + output file |
| Reverse causation | | | timing analysis |
| Outcome leakage | | | definition comparison |
| Censoring handled | | | censored count |
| Second-cohort stability | | | scan-cohort2.csv |
| Dose response | | | dose.csv |
| Feasible to drive in onboarding | | | product notes |

Rejected candidates and why:

- <behaviour>: <reason>

## 5. Starting line

Weekly activation rate under the new definition, last 8 complete signup weeks:

| Signup week | Units | Activated | Rate |
|---|---|---|---|
| | | | |

Query: <file or saved insight link>

## 6. Onboarding redesign brief

Current path to the aha behaviour (7-day cohort funnel):

| Step | Units reaching | Step conversion |
|---|---|---|
| Signed up | | |
| | | |
| Aha behaviour | | |

Biggest drop: <step> (<x%> lost).

Proposed changes:

| # | Change | Step it targets | Why (evidence) | Instrumentation needed |
|---|---|---|---|---|
| 1 | | | | |

Goal (not a forecast): activation from <x%> to <y%>, basis: <reasoning>.
Changes rejected because they would game the metric: <list>.

## 7. Validation experiment (pre-registered)

| Item | Value |
|---|---|
| Design | <A/B / encouragement / holdout> |
| Unit of randomisation | |
| Hypothesis | |
| Primary metric and window | |
| Guardrails | |
| Minimum effect of interest | |
| Sample per arm (calc shown) | |
| Weekly eligible signups | |
| Expected duration | |
| Decision rule | |

## 8. Appendix - reproducibility

- Extract queries: <paths>
- Commands run:
  ```
  python3 scripts/aha_candidates.py ...
  ```
- Output files: scan.csv, scan.json, scan-cohort2.csv, dose.csv
- Data handling: identifiers hashed with salt held by <owner>; exports deleted on <date>.
