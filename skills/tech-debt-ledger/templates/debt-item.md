# <ID>: <imperative title, finishable in one quarter>

- Area: <path or component>
- Owner: <team or person>
- Status: open | planned | in-progress | done | wont-fix
- Deadline (optional): <ISO date and what happens then, e.g. runtime end of life>

## Problem (what a reader can verify)

<Two to four sentences. Concrete: file paths, functions, patterns.>

Evidence:
- <file:line or directory>
- <command and its output summary, e.g. hotspots.md rank 2: 41 commits, 17 fix commits>
- <incident / ticket links>

## Interest (estimate)

- Range: <low>-<high> engineer-hours per month
- Basis: <one sentence: measured proxy, attributable share, conversion assumptions>

## Risk (estimate)

- risk_h: <hours per month> = <probability per month> x <impact hours>
- Basis: <incident history or agreed scale>
- Qualitative flag (security, data loss, compliance): <none / describe>

## Paydown

- Effort: <low>-<high> engineer-days (estimated by <owner>, confidence <low/med/high>)
- Done means: <observable end state, e.g. calc.py split into pricing.py and tax.py, both >80% line coverage, no file over 400 lines>
- Depends on: <other IDs or none>
- How we will see the interest drop: <metric and command, same as the basis>
