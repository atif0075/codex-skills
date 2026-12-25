---
name: backup-disaster-recovery
description: Designs backup and disaster recovery from business RPO and RTO targets - 3-2-1 copies with an immutable or offline copy, restic and Borg for files, pgBackRest, WAL-G and managed snapshots for point-in-time database recovery, S3 Object Lock, cross-account and cross-region copies, monitoring of backup freshness, and scheduled restore drills with timed results. Use when setting up backups, auditing whether existing backups can actually be restored, defining RPO/RTO, preparing a DR runbook, or protecting against ransomware and accidental deletion.
license: MIT
---

# Backup and disaster recovery

A backup counts only once it has been restored. Done well means: every critical dataset
has a written RPO and RTO agreed with its owner, at least one copy lives outside the
production account and cannot be deleted by production credentials, backup freshness is
monitored, and a timed restore drill has met the RTO within the last quarter.

## Inspect first

1. Inventory data stores: databases, object storage, file volumes, secrets and key
   material, SaaS data, infrastructure state (Terraform state, cluster manifests).
2. For each, find the current backup: tool, schedule, retention, location, encryption,
   who can delete it, and the date of the last successful restore test.
3. Read `AGENTS.md`, infra code and cron or systemd timers to see what actually runs, not
   what the wiki says.
4. Ask the owner for RPO (how much data loss is tolerable) and RTO (how long down is
   tolerable). Do not invent business targets; propose tiers and let them choose.

## Targets drive design

| Tier | Example | RPO | RTO | Design |
|---|---|---|---|---|
| 0 | Payments DB | under 1 min | under 15 min | Replica in another zone or region with automated failover, plus PITR |
| 1 | Main app DB | 5 min | 1 h | Continuous WAL/binlog archiving (PITR) + daily full |
| 2 | User uploads | 24 h | 4 h | Versioned bucket + daily cross-account replication |
| 3 | Internal tools | 24 h | 1 day | Nightly snapshot |

Replication is not backup: it copies `DROP TABLE` and ransomware encryption instantly.
Every tier needs point-in-time or versioned copies in addition to replicas.

## The 3-2-1-1-0 rule

- 3 copies of the data, on 2 different media or services, 1 off-site (other region or
  provider), 1 immutable or offline, 0 errors in the last restore verification.
- Immutable means production credentials cannot delete or shorten retention: S3 Object
  Lock in compliance mode, Azure immutable blob policies, GCS bucket lock, AWS Backup
  Vault Lock, or a separate account whose credentials production never holds.

## Tools

| Data | Default |
|---|---|
| PostgreSQL self-managed | pgBackRest or WAL-G: full + incremental + WAL archive for PITR |
| PostgreSQL / MySQL managed (RDS, Cloud SQL, Azure) | Automated backups with PITR enabled + snapshot copies to a second account/region |
| MySQL self-managed | Percona XtraBackup + binlog archiving |
| Files and volumes | restic or Borg (deduplicated, encrypted) |
| Object storage | Versioning + lifecycle + replication to a locked bucket in another account |
| Kubernetes resources and PVs | Velero, plus GitOps repo as the source of truth for manifests |
| Many AWS services | AWS Backup with cross-account copy and Vault Lock |

## restic example

```bash
export RESTIC_REPOSITORY=s3:s3.amazonaws.com/acme-backups/app01
export RESTIC_PASSWORD_FILE=/etc/restic/password      # 0600, also stored in the password manager

restic init                                            # once
restic backup /srv/data --exclude-caches --tag nightly
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune
restic check --read-data-subset=5%                     # verify a sample of pack data
restic snapshots --latest 3
restic restore latest --target /tmp/restore-test --include /srv/data/important
```

- Lose the repository password and the backups are unrecoverable. Store it in two places
  that do not depend on the backed-up system.
- `forget --prune` deletes data; when changing retention flags, run with `--dry-run`
  first and get the user's confirmation.
- Database files copied while the DB runs are inconsistent. Dump (`pg_dump -Fc`) or use
  the DB's backup tool, then back up the dump.

## PostgreSQL PITR essentials

- `archive_mode = on`, `archive_command` (or pgBackRest's `archive-push`) shipping WAL to
  object storage; alert if `pg_stat_archiver.failed_count` grows or `last_archived_time`
  is older than the RPO.
- Full backup weekly, differential or incremental daily, WAL continuous.
- Restore to a time just before an incident with a recovery target
  (`--type=time --target="2026-03-01 14:02:00+00"` in pgBackRest).
- Details belong to `postgres-backup-restore`; this skill sets the policy and drills.

## Monitoring

- Alert on freshness, not just job failure: "newest successful backup older than RPO x 1.5".
  A silently skipped job never fails.
- Track backup size trend; a sudden drop often means a broken include path.
- Push a metric or heartbeat at the end of each job (Prometheus Pushgateway, healthchecks
  ping, CloudWatch metric) and alert when it goes missing.

## Restore drills

Run quarterly for tier 0 and 1, twice a year for others, and after any major infra change.
Follow [references/restore-drill.md](references/restore-drill.md) for the drill procedure,
data checks and the report template; read it when planning or running a drill.

Short version:

- [ ] Restore into an isolated environment, never over production
- [ ] Time every phase: locate backup, provision, transfer, restore, verify, cut over
- [ ] Verify data, not just exit codes: row counts, latest timestamps vs RPO, checksums
      on sample files, application smoke test
- [ ] Record measured RPO and RTO and compare with targets
- [ ] File follow-ups for every manual step that was not in the runbook

## DR runbook contents

- Decision criteria and who declares a disaster.
- Ordered recovery steps per tier, with exact commands and where credentials are found
  when the primary SSO or password manager is also down (break-glass accounts).
- Dependencies order: network and DNS, secrets, databases, then apps.
- Communication plan and status page owner.
- How to fail back afterwards.

## Safety

Restores over existing data, deleting backups or snapshots, changing retention or lock
settings, and failing over production are destructive or outward-facing. Prepare commands
and wait for the user's explicit confirmation before running any of them, and always
restore to a new target first.

## Verification

- Inventory table complete, each row with tool, location, immutability and last tested restore.
- Freshness alert fires in a test (pause a job in staging).
- A drill has restored each tier 0 and 1 dataset within its RTO, with data checks passed.

## Output template

```markdown
## Backup and DR review: <system>
| Dataset | Tier | RPO / RTO target | Backup | Off-site | Immutable | Last restore test | Measured RTO |
|---|---|---|---|---|---|---|---|
| orders-db | 1 | 5 min / 1 h | pgBackRest + WAL to S3 | eu-west-2 copy | Object Lock 35 d | 2026-09-14 | 42 min |
Gaps: <untested datasets, single-account storage, missing freshness alerts>
Actions needing approval: <retention changes, deletions, failover tests>
```
