---
name: cron-scheduling
description: Sets up scheduled jobs that run exactly when intended and exactly once - cron expressions, time zones and DST traps, overlap prevention with advisory locks, Redis locks or flock, catch-up after downtime, idempotent watermark windows, and dead-man's-switch monitoring - across crontab, systemd timers, Kubernetes CronJobs, GitHub Actions schedules, Vercel and Cloudflare cron, EventBridge Scheduler and in-app schedulers. Includes a script that prints next run times and DST hazards. Use when adding a nightly or periodic job, a job ran twice or never, or a schedule must follow local time.
license: MIT
---

# Cron scheduling

Done well means: the job fires from exactly one scheduler, never runs twice at once,
processes a well-defined time window so retries and catch-up are safe, behaves predictably
across DST, and someone is alerted when it silently stops running.

## Pick where the schedule lives

| Runtime | Default scheduler | Time zone | Notes |
|---|---|---|---|
| Kubernetes | `CronJob` | `spec.timeZone` (stable since 1.27) | `concurrencyPolicy: Forbid`, set `startingDeadlineSeconds` |
| Single Linux VM | systemd timer | `OnCalendar=... Europe/Berlin` or UTC | `Persistent=true` catches up after downtime |
| Legacy box | crontab | Host zone; `CRON_TZ` only in some cron implementations | Minimal env: absolute paths, explicit `PATH` |
| GitHub repo automation | Actions `on.schedule` | UTC | Runs can start late; avoid minute 0; public repos disable schedules after 60 days of inactivity |
| Vercel | `crons` in `vercel.json` | UTC | Hits a route; check `Authorization: Bearer $CRON_SECRET` |
| Cloudflare Workers | `[triggers] crons` in wrangler config | UTC | `scheduled()` handler |
| AWS | EventBridge Scheduler | `ScheduleExpressionTimezone` | 6-field `cron(0 3 * * ? *)` syntax |
| App with a job system | Sidekiq/Solid Queue recurring, Celery beat, BullMQ repeatable jobs, Laravel scheduler | Library-specific | Scheduler enqueues; workers run. Exactly one scheduler process |

Prefer the platform scheduler that enqueues work into your existing job system
(`background-jobs`) over in-process timers (`node-cron`, `setInterval`) inside web replicas:
three replicas means three runs. Long multi-step workflows belong in `temporal-workflows`.

## Before changing anything

1. Read `AGENTS.md` for how the app is deployed and how many replicas run.
2. Find existing schedules: `rg -n "cron|schedule|OnCalendar|CronJob|recurring|beat_schedule|repeat:" -g '!node_modules'`.
3. For each job write down: purpose, frequency, expected duration, what happens if it runs
   twice, what happens if it is skipped, and who must be alerted.

## Expressions and time zones

```text
┌ minute (0-59)  ┌ hour (0-23)  ┌ day of month (1-31)  ┌ month (1-12)  ┌ day of week (0-6, Sun=0)
17 3 * * *            03:17 daily
*/15 9-17 * * 1-5     every 15 min, 09:00-17:45, Mon-Fri
0 0 1 * *             midnight on the 1st
0 9 1 * 1             09:00 on the 1st OR on any Monday (both day fields set = OR)
```

Rules:

- Schedule in UTC unless the business rule is explicitly local ("send at 08:00 Berlin time").
- Local-time schedules between 01:00 and 03:00 hit DST: once a year the time does not exist
  (skipped or shifted, depending on the scheduler) and once it occurs twice.
- Spread load: use odd minutes (`17`, `43`) instead of `0`, which every system on the
  planet also uses.
- Per-user local times ("each user's 9 am") are not one cron line. Run every 15 minutes in
  UTC and select users whose local time falls in the window.

Check any expression before committing it (standard library, offline):

```bash
python3 scripts/cron_next.py "30 2 * * *" --tz Europe/London --count 5
python3 scripts/cron_next.py "*/10 * * * *" --tz UTC --fail-on-dst   # exit 1 on DST hazards
```

It prints the next runs in local time and UTC and lists DST gaps and overlaps over the next
12 months. It exits 2 for invalid expressions or schedules that never fire (such as Feb 30).
For systemd, `systemd-analyze calendar "Mon..Fri *-*-* 09:00:00 Europe/Berlin"` does the same.

## Make every run safe

### 1. Overlap lock

| Environment | Lock |
|---|---|
| Kubernetes CronJob | `concurrencyPolicy: Forbid` (plus an app-level lock if the job can also be triggered manually) |
| Shared Postgres | `pg_try_advisory_lock` on a fixed key, held by a dedicated connection |
| Shared Redis | `SET lock:job:<name> <token> NX PX <ttl>`, extend while running, compare-and-delete to release |
| Single host | `flock -n /run/lock/<job>.lock <command>` |
| Laravel | `->withoutOverlapping()->onOneServer()` |

```python
def run_exclusive(conn, name: str, fn):
    with conn.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(hashtext(%s))", (f"job:{name}",))
        if not cur.fetchone()[0]:
            log.info("job %s already running, skipping", name)
            return
        try:
            fn()
        finally:
            cur.execute("SELECT pg_advisory_unlock(hashtext(%s))", (f"job:{name}",))
```

Session-level advisory locks do not work through PgBouncer transaction pooling; use a direct
connection for the lock, or `pg_try_advisory_xact_lock` inside one transaction for short jobs.

### 2. Idempotent window, not "the last 24 hours"

```sql
-- job_runs(job text, window_end timestamptz, status text)
-- Process [last successful window_end, now() - safety_lag), then record the new window_end.
```

- A watermark table makes retries, catch-up and manual reruns safe: each run processes
  exactly the unprocessed window.
- Leave a safety lag (for example 5 minutes) for late-arriving rows and replica lag.
- Writes inside the job are upserts keyed by business IDs, so a crash mid-run can be rerun.

### 3. Timeouts and catch-up

- Give each run a hard timeout below the schedule interval (`activeDeadlineSeconds`,
  `TimeoutStartSec`, job-level timeout).
- Decide catch-up explicitly: systemd `Persistent=true` runs once after downtime; Kubernetes
  runs a missed schedule only within `startingDeadlineSeconds` (and stops scheduling after
  more than 100 misses without it). With a watermark, one late run covers all missed windows.

## Kubernetes example

```yaml
apiVersion: batch/v1
kind: CronJob
metadata: { name: invoice-reminders }
spec:
  schedule: "17 7 * * *"
  timeZone: "Europe/Berlin"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 3600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: job
              image: registry.example.com/app:1.42.0
              args: ["node", "dist/jobs/invoice-reminders.js"]
```

## systemd example

```ini
# /etc/systemd/system/cleanup.timer
[Timer]
OnCalendar=*-*-* 03:17:00 UTC
Persistent=true
RandomizedDelaySec=120

[Install]
WantedBy=timers.target
```

The matching `cleanup.service` uses `Type=oneshot` and `TimeoutStartSec=20min`. Enabling a
timer on a production host changes that host: confirm with the user first.

## Monitoring

A failed run that nobody notices and a run that never started look identical: silence.

- **Dead man's switch:** ping a heartbeat monitor (Healthchecks.io, Cronitor, Sentry Cron
  Monitors, Better Stack) at start and on success; alert when no success arrives within
  interval + grace.
- **Metric:** export `job_last_success_timestamp_seconds{job="..."}` and alert on
  `time() - job_last_success_timestamp_seconds > 2 * interval`.
- Log start, end, duration, rows processed and window bounds with one `run_id`.
- Alert on duration creeping toward the interval: overlaps start there.

## Workflow checklist

- [ ] Inventory jobs with frequency, duration, double-run and skip consequences
- [ ] Choose one scheduler per job; remove in-process timers from web replicas
- [ ] Validate expressions and DST behaviour with `scripts/cron_next.py`
- [ ] Add overlap lock, timeout, and watermark-based idempotent window
- [ ] Add heartbeat or last-success metric with an alert
- [ ] Test: run twice concurrently (second skips), kill mid-run then rerun (no duplicates)

## Gotchas

- Cron's minimal environment: no `PATH`, no shell profile, `%` must be escaped in crontab.
- Both day-of-month and day-of-week set means OR, not AND.
- Containers default to UTC while developers think in local time; state the zone in the job name or comment.
- Celery beat or any scheduler process running in more than one replica duplicates every job.
- Jobs that send emails, charge cards or delete data need explicit user confirmation before
  the first production run, plus a dry-run mode that logs what would happen.
