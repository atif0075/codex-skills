# Data Quality Contracts - Evidence Report

Organization / domain: <name>
Date range of work: <start> to <end>
Prepared by: Codex with <user name> reviewing

## 1. Summary

<3-5 sentences: which datasets are now under contract, where each check runs, what was
proven to fire, and what is still in warn mode.>

## 2. Baseline (before contracts)

Period reviewed: <dates>   Source: <incident tracker / postmortems link>

| Incident | Dataset | Upstream change | Detected by | Detection delay | Impact |
|---|---|---|---|---|---|
| | | | | | |

## 3. Contracts in force

| Contract | Version | File (repo:path) | Producer owner | Consumer owner(s) | Approval PR |
|---|---|---|---|---|---|
| | | | | | |

`contract_check.py validate` output for each:

```
<paste>
```

## 4. Producer-side enforcement

| Contract | CI system / workflow file | Mode (warn / required) | Failing PR (breaking change) | Passing PR (additive change) |
|---|---|---|---|---|
| | | | <link + exit code> | <link> |

Typed-schema checks (buf breaking / schema registry compatibility / migration guard):
<what is wired, with links>

## 5. Warehouse checks

| Contract | Check type | Implementation (dbt test / SQL / check-sample) | Schedule | Controlled firing evidence | Clean run evidence |
|---|---|---|---|---|---|
| | schema | | | | |
| | semantic | | | | |
| | freshness | | | | |
| | volume | | | | |

## 6. Incident path

| Contract | Alert route | Runbook link | Circuit breaker mechanism | Tabletop date and notes |
|---|---|---|---|---|
| | | | | |

Alert that reached the producer channel during testing: <link/screenshot>

## 7. First week of results

Query used:

```sql
<results-table query>
```

| Contract | Check | Runs | Fails | Actionable | Noise | Tuning change (contract version) |
|---|---|---|---|---|---|---|
| | | | | | | |

## 8. Effect on incidents

<"Baseline recorded, effect not yet measurable" until a comparable period has passed.
Otherwise: incidents and detection delay for the comparable period, with source.>

## 9. Open items

- <dataset not yet contracted, check still in warn mode, owner missing, ...>
