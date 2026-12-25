---
name: capacity-planning
description: Produces capacity plans and back-of-envelope estimates - peak requests per second from users and traffic shape, instances from load-tested per-instance throughput and target utilisation, Little's law concurrency, connection pools, storage and egress growth, zone-failure headroom - with a standard-library calculator script and explicit assumptions. Use when asked how many servers or pods a launch needs, whether the database will survive 10x traffic, to size a queue worker fleet, estimate storage for a year, or sanity-check numbers in a system design.
license: MIT
---

# Capacity planning

Done well means every number in the plan traces to a measurement or a labelled
assumption, the plan names the first resource that will run out and when, peak load
fits with a zone down at a utilisation where latency still meets the SLO, and there is a
trigger (metric and threshold) that says when to revisit it.

## Before estimating

1. Read `AGENTS.md` and the deployment config: instance or pod sizes, replica counts,
   autoscaling limits, database instance class, connection pool sizes.
2. Collect current numbers from metrics (ask the user for dashboard access or exports
   if they are not in the repo): peak rps per endpoint, p50/p99 latency, CPU and memory
   at peak, DB connections, queue depth, storage growth per month. Use the busiest hour
   of the busiest day in the last 90 days, not the monthly average.
3. Get the forecast from the user: launch date, expected users, marketing events,
   seasonal peaks, growth rate. Mark anything you assume.

## Core relationships

| Relationship | Use |
|---|---|
| Average rps = daily requests / 86,400 | From users and actions to load |
| Peak rps = average x peak factor | Typical peak factors: 2 to 4 for consumer daytime traffic, 5 to 10+ for launches, sales or push notification fan-out |
| Concurrency L = arrival rate x time in system (Little's law) | In-flight requests, threads, DB connections, worker count |
| Response time ~ service time / (1 - utilisation) (single-queue approximation) | Why 60 to 70% target utilisation: at 80% queueing multiplies latency about 5x, at 90% about 10x |
| Instances = peak rps / (per-instance rps x target utilisation) | Fleet size |
| Storage = records/day x bytes/record x retention x copies | Disk, backups, replicas |
| Egress bits/s = rps x response bytes x 8 | Network, CDN and transfer cost |

Rough latency scale for sanity checks: in-memory lookup well under a microsecond,
same-AZ network round trip around 0.5 ms, SSD random read around 0.1 ms, cross-region
round trip 30 to 150 ms. If an estimate implies a request does 200 sequential
cross-AZ calls, the design, not the fleet size, is the problem.

## Workflow

```markdown
- [ ] Current peak load and resource use per tier (web, workers, DB, cache, queue)
- [ ] Forecast peak at the planning horizon (growth, events, peak factor)
- [ ] Per-instance capacity from a load test at SLO latency
- [ ] Size each tier at target utilisation; add zone-loss headroom
- [ ] Check derived limits: DB connections, IOPS, cache memory, partition counts, quotas
- [ ] Storage and egress growth over the horizon
- [ ] Identify the first bottleneck and the date it hits
- [ ] Write the plan with assumptions, triggers and cost
```

### 1. Measure per-instance capacity

Theoretical numbers mislead. Load test one instance (or one pod) with a realistic request
mix and increase load in steps until p99 exceeds the SLO or errors appear; the last good
step is the per-instance capacity. Note which resource saturated first (CPU, memory, DB
pool, a downstream). Running load tests against shared or production environments needs
user approval; default to a staging copy.

### 2. Run the numbers

Use the bundled calculator so the assumptions print alongside the results:

```bash
python3 scripts/capacity.py --dau 2000000 --requests-per-user 40 --peak-factor 3 \
  --per-instance-rps 450 --latency-ms 80 --zones 3 --survive-zone-loss \
  --monthly-growth 0.05 --months 12 \
  --writes-per-user 5 --bytes-per-write 1200 --retention-days 365 --replication 3 \
  --response-kb 8
```

It prints peak rps now and at the horizon, instances needed, the zone-spread total,
utilisation, in-flight requests (Little's law), data growth and egress. It exits 2 when
peak utilisation exceeds 80%, and 2 with a usage message on invalid input. Use
`--peak-rps` instead of `--dau` when peak traffic is measured directly.

### 3. Check derived limits

Fleet size is rarely the first limit. For each tier compute:

- Database connections: instances x pool size per instance must stay under the
  database's max connections minus admin headroom. 30 pods x pool 20 = 600 connections,
  over many managed Postgres defaults; add a pooler (PgBouncer, RDS Proxy) or shrink pools.
  Size pools with Little's law: queries/s x mean query time, plus a small margin.
- Database throughput: peak write rps and read rps against measured IOPS and CPU;
  replication lag on read replicas under write peaks.
- Cache: working set size x overhead (Redis uses roughly 1.5 to 2x raw value size with
  keys and structures) must fit in memory with eviction headroom.
- Queues and streams: partitions or shards x per-partition throughput; consumer count
  cannot usefully exceed partitions in Kafka-style systems.
- Workers: workers = jobs/s x mean job duration, sized for the backlog drain time you
  can tolerate after a spike.
- Cloud quotas and limits: instance quotas per region, load balancer limits, API rate
  limits of third parties at peak.

### 4. Headroom and failure

- Size so peak fits with one zone lost (N+1 zones) at no more than about 80 to 85%
  utilisation; when healthy, that lands near 50 to 60%.
- Autoscaling covers gradual change, not step changes: scale-up takes minutes (node
  provisioning, image pull, warm-up). For known spikes, pre-scale and say so in the plan.
- Keep minimum replicas high enough that a single pod failure does not overload the rest.

## Gotchas

- Averages hide peaks; daily averages hide hourly peaks; per-second spikes from cron
  jobs or push fan-out hide inside per-minute metrics.
- Linear extrapolation fails at contention points: lock contention, a hot partition,
  single-threaded components (Redis main thread, a single DB writer).
- Retries during incidents multiply load; include a retry factor for the failure case.
- Storage estimates often forget indexes (commonly 30 to 100% of table size), WAL or
  binlog, backups, and replicas.
- Load test numbers from a cold cache or empty database are optimistic; seed realistic
  data volumes first.

## Verification

- Recompute one number by hand (for example peak rps) and confirm the script agrees.
- Compare the model with today: plug in current traffic and check the predicted
  instance count and utilisation match what production shows within about 20%. If not,
  fix the per-instance capacity or peak factor before forecasting.
- After launch or at the next peak, record actual versus predicted and update the inputs.

## Output template

```markdown
## Capacity plan: <system>, horizon <date>
**Assumptions:** DAU 2.0M growing 5%/month; 40 req/user/day; peak factor 3 (measured
2026-09); per-instance 450 rps at p99 < 300 ms (load test 2026-10-20, CPU-bound).

| Tier | Peak now | Peak at horizon | Capacity per unit | Units needed | Planned (zone-safe) | Utilisation healthy |
|---|---|---|---|---|---|---|
| API pods | 2,778 rps | 4,988 rps | 450 rps | 19 | 30 (10/zone) | 37% |
| Postgres | 900 conn | ... | max 1,000 | | add PgBouncer | |

**First bottleneck:** Postgres connections in ~4 months at current growth.
**Actions:** <ordered list with owners>
**Revisit when:** peak rps > 4,000 for a week, or p99 > 250 ms at peak, or 2026-04-01.
**Cost estimate:** <monthly, per tier, method>
```
