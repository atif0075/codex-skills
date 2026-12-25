---
name: background-jobs
description: Designs and fixes background job processing with BullMQ, Sidekiq, Celery and Postgres-backed queues (Solid Queue, River, Oban, pg-boss, graphile-worker) - enqueue after commit, small ID-based payloads, idempotent handlers, retry and backoff classification, dead jobs, timeouts, queue separation, graceful shutdown and queue-latency monitoring. Use when moving slow work out of a request, adding a worker, jobs run twice or vanish, retries hammer a dependency, queues back up, or when choosing a job library.
license: MIT
---

# Background jobs

A job system is healthy when every job can run twice without harm, jobs are enqueued
only for data that actually committed, failures are split into "retry later" and "never
retry", and someone is alerted when the oldest waiting job gets too old.

## Choose the queue

| Situation | Default |
|---|---|
| Node/TypeScript with Redis available | BullMQ |
| Ruby on Rails | Solid Queue (Rails 8 default) or Sidekiq for high throughput |
| Python / Django | Celery with Redis or RabbitMQ; Procrastinate or Dramatiq for simpler needs |
| Go | River (Postgres) or Asynq (Redis) |
| Elixir | Oban (Postgres) |
| Need transactional enqueue with the business write | A Postgres-backed queue in the same database |
| Multi-step, long-running, human-in-the-loop processes | Not a job queue: use temporal-workflows |
| Fan-out events consumed by several services | A broker: use rabbitmq-messaging or aws-sqs-sns |
| Run every N minutes / cron | Scheduler on top of the queue: use cron-scheduling |

Stay with the library already in the lockfile unless it cannot meet a hard requirement.

## Workflow

```
- [ ] 1. Inventory the queue setup and failure history
- [ ] 2. Design the job contract
- [ ] 3. Enqueue safely
- [ ] 4. Write an idempotent handler
- [ ] 5. Configure retries, timeouts and dead jobs
- [ ] 6. Size concurrency and separate queues
- [ ] 7. Shutdown, deploy and monitor
```

### 1. Inventory

Read `AGENTS.md`, the worker entrypoint, queue config (`sidekiq.yml`, `celery.py`,
`config/queue.yml`, BullMQ `new Worker(...)` calls), the process manager (Procfile,
Kubernetes Deployment) and recent failed/dead jobs if accessible. Note broker, retry
defaults, concurrency, and how workers are stopped on deploy.

### 2. Job contract

- Payload holds identifiers and small scalars (`{ "invoiceId": "inv_1" }`), never whole
  ORM objects, file contents or secrets. The handler loads fresh state.
- Payload is JSON-native and versioned when its shape changes; old jobs already in the
  queue must still deserialize after a deploy.
- One job does one unit of work. Large batches fan out into child jobs with a parent
  that tracks completion.
- Give jobs deterministic IDs when duplicates are possible (`send-receipt-inv_1`) and
  use the library's dedupe feature.

### 3. Enqueue safely

Enqueueing inside a database transaction that later rolls back produces jobs for rows
that do not exist; enqueueing before commit lets the worker run before the row is
visible.

| Stack | Enqueue after commit |
|---|---|
| Django | `transaction.on_commit(lambda: send_receipt.delay(invoice.id))` |
| Rails | `after_commit` callbacks, or Active Job's after-commit enqueue support in recent Rails |
| SQLAlchemy / generic | collect jobs during the unit of work, enqueue after `commit()` returns |
| Postgres-backed queue | insert the job in the same transaction (this is the strongest option) |

If the enqueue after commit can fail (Redis down), the event can be lost; for
must-not-lose work use a Postgres queue or the outbox pattern (see outbox-pattern).

### 4. Idempotent handler

Every mainstream queue is at-least-once: crashes, lock expiry and redelivery all cause
repeats.

```python
@app.task(bind=True, acks_late=True, autoretry_for=(TransientError,),
          retry_backoff=True, retry_backoff_max=600, retry_jitter=True, max_retries=8)
def send_receipt(self, invoice_id: str) -> None:
    invoice = Invoice.objects.get(pk=invoice_id)
    if invoice.receipt_sent_at:            # already done: exit quietly
        return
    email_provider.send(
        to=invoice.customer_email,
        template="receipt",
        idempotency_key=f"receipt:{invoice_id}",   # provider-side dedupe if supported
    )
    Invoice.objects.filter(pk=invoice_id, receipt_sent_at__isnull=True).update(
        receipt_sent_at=timezone.now()
    )
```

Patterns: check-then-act guarded by a conditional update, unique constraints on the
effect, upserts, and passing idempotency keys to external APIs.

### 5. Retries, timeouts, dead jobs

Classify errors explicitly:

| Error | Action |
|---|---|
| Network error, timeout, 429, 5xx, deadlock, lock timeout | Retry with exponential backoff and jitter |
| Validation error, 4xx from a dependency, missing record that will never exist | Fail permanently (BullMQ `UnrecoverableError`, Celery: do not list it in `autoretry_for`, Sidekiq: `retry: false` or rescue and discard) |
| Record not yet visible (replication lag) | A few short retries, then fail |
| Bug in the handler | Fail; fix and replay from the dead set |

- Every job has a timeout shorter than the broker's redelivery window (Celery Redis
  `visibility_timeout`, BullMQ `lockDuration` with lock renewal, SQS visibility timeout);
  otherwise long jobs are redelivered while still running.
- Wrap external calls in their own timeouts; a job timeout is the last resort.
- Exhausted retries land in a dead set/failed queue. Alert on it, keep jobs long enough
  to replay (7-30 days), and add a replay command.

### 6. Concurrency and queue separation

- Separate queues by latency class (`critical`, `default`, `bulk`) so a backfill cannot
  delay password-reset emails. Give critical queues dedicated workers, not just weights.
- Concurrency is bounded by the scarcest downstream resource: database connections
  (`concurrency x processes <= pool budget`), third-party rate limits, memory per job.
- Throttle jobs that call rate-limited APIs with a limiter (BullMQ `limiter`, Sidekiq
  Enterprise limiters, a token bucket) instead of letting them fail and retry.
- CPU-heavy jobs in Node block the event loop; use sandboxed processors or a separate
  worker pool.

### 7. Shutdown, deploys, monitoring

- On SIGTERM, stop fetching, let in-flight jobs finish within a grace period, then exit.
  Set the orchestrator's termination grace period longer than the longest normal job.
- Deploy handler changes compatible with jobs already enqueued (accept old and new
  payloads for one release).
- Monitor per queue: depth, oldest-job age (the best single alert), processing time
  p95, failure rate, dead-set size. Alert on age, not depth.

Framework-specific configuration (BullMQ, Sidekiq, Celery, Postgres queues) with the
settings that most often cause lost or duplicated jobs is in
[references/frameworks.md](references/frameworks.md); read the section for the library
in use before changing its config.

## Gotchas

- Passing ORM objects as job arguments serializes stale state (or fails outright).
- Retrying non-idempotent jobs sends duplicate emails and double charges.
- Infinite retries with no dead state hide a broken handler for weeks.
- Scheduled/delayed jobs on a Redis broker with a short visibility timeout can execute
  multiple times (a known Celery trap).
- A single queue for everything means queue depth alerts fire on backfills and miss
  real latency problems.
- Killing workers with SIGKILL during deploy loses or repeats in-flight jobs depending
  on the library's fetch semantics.

## Verification

- Unit test each handler twice with the same payload and assert one side effect.
- Test a transient failure retries and a permanent failure goes straight to dead.
- In an integration environment, kill a worker mid-job and confirm the job is retried
  and completes exactly once in effect.
- Enqueue inside a rolled-back transaction and confirm no job runs.
- Check dashboards or metrics expose oldest-job age per queue.

## Output template

```markdown
## Job: <name>
- Queue / priority class: <queue>
- Payload: <fields, version>
- Enqueue point: <after commit mechanism>
- Idempotency: <guard>
- Retry policy: <attempts, backoff, permanent errors>
- Timeout: <job> (< redelivery window <value>)
- Concurrency limit: <n, reason>
- Alerts: <oldest age threshold, dead set>
```
