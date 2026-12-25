# Runbook automation program: <team>

| Field | Value |
|---|---|
| Dates | <start> to <end> |
| Runbook source | <wiki/repo link> |
| Incident data source | <PagerDuty/Opsgenie export, window> |
| Trigger mode | human-triggered / auto-remediation (per automation) |
| Approver | <name> |

## 1. Summary

| Metric | Value | Basis |
|---|---|---|
| Runbooks inventoried | | |
| Runbooks automated (this engagement) | | |
| Manual steps eliminated | | |
| Toil removed (measured) h/30d | | page data |
| Toil removed (estimated) h/30d | | labeled estimate |
| Runbooks flagged as bug-workarounds | | recommend root-cause fix |

## 2. Ranked inventory

```text
$ python3 scripts/runbook_rank.py --runbooks runbooks.csv --pages page-counts.csv --out ranked.csv
```

Top items and why (value = frequency x manual minutes; risk flags shown).

## 3. Automated runbooks

For each:

### <runbook id>: <title>
- Trigger: <alert>
- Steps (classified): observe / decide / mutate / human-gate / notify
- Destructive steps and rollback:
- Dry-run plan (pasted):

```text
$ python3 .rb/<name>.py --host staging-1 --dry-run
```

- Idempotency proof (second run is a no-op, from the audit log):
- Failure-injection result (preflight fail stops before mutation):
- Supervised live run reviewed on <date> by <name>.
- Alert link updated: <yes/no>.

## 4. Toil ledger

```text
$ python3 scripts/runbook_rank.py --toil-ledger ranked.csv --automated automated.csv --out ledger.md
```

(Paste the ledger; measured and estimated kept separate.)

## 5. Auto-remediation (if any)

| Automation | Blast radius | Rate limit | Kill switch | Alerts on fire | Owner sign-off |
|---|---|---|---|---|---|

## 6. Recommendations

- Runbooks that should become root-cause fixes instead of permanent automation:
- Next batch to automate (from ranked.csv):

## 7. Limitations

- Which toil numbers are estimates and their basis:
- Runbooks not automated and why:
