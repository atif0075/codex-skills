# Restore drill procedure

Use this when planning or running a restore test. The goal is a measured RPO and RTO and a
runbook that a tired on-call engineer can follow without the author present.

## Before the drill

- Pick the scenario. Rotate between them across drills:
  - Accidental deletion: restore one table, bucket prefix or directory to a point in time.
  - Full loss of a database or volume: rebuild from backups only.
  - Region or account loss: restore in a different region or account using only the
    off-site copy and break-glass credentials.
  - Ransomware: assume production credentials are compromised; restore from the
    immutable copy without using them.
- Choose the person running it: ideally not the one who built the backups.
- Prepare an isolated target (separate VPC, namespace or account) with no route to
  production writes. Confirm that application config in the restored environment cannot
  send email, charge cards or call production webhooks.
- Write down the target point in time and the expected data at that point (for example,
  the newest order ID created before 14:00 UTC).
- Tell stakeholders the window; a restore can load shared storage or networks.

## Timeline to record

| Phase | Start | End | Duration | Notes |
|---|---|---|---|---|
| Declare and locate backup | | | | Which backup, how found |
| Obtain credentials and access | | | | Break-glass path worked? |
| Provision target | | | | |
| Transfer data | | | | Throughput MB/s |
| Restore and replay logs | | | | |
| Verify data | | | | |
| Application smoke test | | | | |
| Total (RTO) | | | | Compare with target |

Measured RPO = target point in time minus timestamp of the newest data actually present.

## Data verification checklist

- Row counts for the largest and most important tables compared with a production
  snapshot taken at the same point in time (allow for writes after the target).
- Newest timestamp in key tables (`max(created_at)`) within the RPO of the target time.
- Referential integrity spot checks: orphaned foreign keys, missing parent rows.
- Checksums (`sha256sum`) of a random sample of restored files against the source.
- Database consistency check where available (`pg_amcheck`, `mysqlcheck`, `DBCC CHECKDB`).
- Application smoke test: log in, read a recent record, run a read-only report.
- Encryption: confirm the restore did not require a key that exists only in the lost system.

## Common findings

- Backups encrypted with a key stored on the server that was lost.
- Restore needs a tool version no longer installed anywhere.
- Transfer from cold storage tiers (Glacier Deep Archive and similar) takes hours to
  start; RTO assumptions ignored retrieval time.
- Runbook references a person, wiki or SSO that is unavailable in the scenario.
- Backup job succeeded but excluded a newly added directory or schema.
- Point-in-time recovery fails because a WAL or binlog segment is missing in the chain.

## Drill report template

```markdown
## Restore drill: <dataset>, <date>
Scenario: <accidental deletion | full loss | region loss | ransomware>
Operator: <name>   Observer: <name>
Target point in time: <timestamp>   Backup used: <id and location>

Results
- RTO target <x>, measured <y> -> pass | fail
- RPO target <x>, measured <y> -> pass | fail
- Data checks: <passed / failed items>

Problems encountered
1. <problem> -> follow-up <ticket>, owner, due date

Runbook changes made
- <step added or corrected>

Next drill: <date and scenario>
```

## After the drill

- Tear down the isolated environment, including restored copies of personal data, once
  the user confirms the report is saved.
- Update the inventory table with the test date and measured RTO.
- Fix runbook gaps immediately while details are fresh.
