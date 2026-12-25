# <Project name>: Technical Proposal

- Prepared for: <!-- client / stakeholder --> Prepared by: <!-- supplier / team -->
- Date: <!-- YYYY-MM-DD --> Version: <!-- v1 draft --> Valid until: <!-- user decides -->
- Status: DRAFT - commercial and legal terms to be confirmed by <!-- user -->

## 1. Summary

<!-- Five sentences: the problem, the recommended option, the effort range with percentile,
     the schedule range, and the main risk. Must match the appendix numbers exactly. -->

## 2. Understanding of the problem

<!-- Restatement the client would agree with. Known / assumed / unknown table if useful. -->

## 3. Scope

| # | Outcome (actor + capability + constraint) | Acceptance |
|---|---|---|
| S1 | | |

### Non-goals

- <!-- at least five, specific -->

### Assumptions

| # | Assumption | If false |
|---|---|---|
| A1 | | |

## 4. Options considered

| Criterion | Option A | Option B (recommended) | Option C |
|---|---|---|---|
| Time to first release | | | |
| Effort range (P50-P80) | | | |
| Run cost (order of magnitude, sourced) | | | |
| Operational burden | | | |
| Fit with your team | | | |
| Main risk | | | |

Recommendation and reasons:

<!-- 2-3 sentences. Architecture diagram below. -->

```mermaid
flowchart LR
  A --> B
```

## 5. Plan

| Phase | What you see at the end (demo / milestone) | Effort P50-P80 | Calendar |
|---|---|---|---|
| Discovery | | | |
| Build | | | |
| Hardening | | | |
| Launch + hypercare | | | |

Team and focus factor: <!-- e.g. 3 engineers, focus factor 0.7, stated basis -->

## 6. Estimate

| Measure | P50 | P80 | P90 |
|---|---|---|---|
| Effort, tasks only (person-days) | | | |
| Effort, tasks + risk register | | | |
| Cost at stated rate (if T&M) | | | |

What the percentiles mean: P80 means that in 80% of simulated outcomes, on the modelled tasks
and risks, the total effort was at or below this figure. It is not a guarantee.

Commercial model and price: <!-- user's decision: T&M / capped / fixed / phased, at which percentile -->

## 7. Risk register

| # | Risk | Probability | Impact (days) | Basis | Mitigation | Owner (client / supplier) |
|---|---|---|---|---|---|---|
| R1 | | | | | | |

## 8. What we need from you

<!-- access, people's time, approvals, data, decisions with dates -->

## 9. Open questions

| # | Question | Changes | Needed by |
|---|---|---|---|
| Q1 | | | |

---

## Appendix A: Work breakdown

<!-- paste wbs.csv as a table: id, task, phase, O, M, P, notes -->

## Appendix B: Estimate output (evidence)

Command:

```
python3 scripts/estimate.py wbs.csv --risks risks.csv --runs <n> --seed <s> --correlation <c> [--rate <r>]
```

Output:

<!-- paste out/estimate.md verbatim, including data-quality warnings and how each was resolved -->

## Appendix C: Discovery log

<!-- questions asked, answers received with date and source -->
