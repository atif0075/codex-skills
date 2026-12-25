---
name: latency-budgets
description: Builds end-to-end latency budgets for a user-facing request and splits them across hops - edge, gateway, services, databases, third-party APIs - at p50, p99 and p99.9, accounting for fan-out tail amplification, retries, queueing and coordinated omission, with timeouts and deadlines that fit inside the budget. Includes a stdlib script that computes percentiles from raw samples, checks them against a budget and shows fan-out risk. Use when defining latency targets for a new API or page, when p99 is far worse than p50, when a call graph fans out to many services, or when timeouts and retries are set without a plan.
license: MIT
---

# Latency budgets

Done well means: the end-to-end target comes from the user experience, every hop on the
critical path has an allocation at the percentile that matters (usually p99), the
allocations add up with headroom, timeouts and retries are derived from the budget rather
than defaults, and measurements use correct percentiles from raw data, not averages.

## Principles

- Budget at tail percentiles. p50 describes the typical request; users and SLOs feel p99.
- Averages of percentiles are meaningless; percentiles do not add. Budget per hop, then
  validate end to end with measured distributions.
- Fan-out amplifies tails: if a request waits on N parallel calls, each with a 1% chance
  of being slow, the chance the request is slow is `1 - 0.99^N` (N = 10 -> ~10%,
  N = 100 -> ~63%). A per-call p99 becomes the request's p90 or worse.
- Queueing explodes near saturation: latency rises sharply above ~70–80% utilisation.
  Budgets assume a utilisation target; capacity planning keeps you there
  (`$capacity-planning`).
- Load generators that wait for responses before sending the next request hide stalls
  (coordinated omission). Use open-model load (k6 `constant-arrival-rate`, wrk2,
  Gatling open injection) when measuring tails.

## Workflow

```
- [ ] 1. Set the end-to-end target from UX/SLO (e.g. API p99 ≤ 400 ms; page LCP ≤ 2.5 s)
- [ ] 2. Draw the critical path: sequential hops vs parallel fan-out, from a real trace
- [ ] 3. Measure each hop's current p50/p99 (traces, histograms, raw samples)
- [ ] 4. Allocate the budget per hop with 15-25% headroom; find hops that cannot fit
- [ ] 5. Derive timeouts, retry policy and deadlines from the allocations
- [ ] 6. Fix or redesign the hops that do not fit (parallelise, cache, hedge, drop from critical path)
- [ ] 7. Verify end to end under open-model load at target throughput; wire alerts to SLOs
```

## Allocation example

Target: `GET /checkout/summary` p99 ≤ 400 ms at the edge.

| Hop | Type | Measured p99 | Budget p99 | Timeout |
|---|---|---|---|---|
| CDN/edge + TLS to origin | sequential | 25 ms | 30 ms | - |
| Gateway + auth | sequential | 18 ms | 25 ms | 50 ms |
| Checkout service own work | sequential | 40 ms | 50 ms | - |
| Cart, pricing, inventory | parallel fan-out (3) | 60 / 140 / 90 ms | 150 ms (slowest of three) | 180 ms each |
| Postgres (2 queries, sequential) | sequential | 2 x 30 ms | 70 ms | 100 ms statement timeout |
| Serialisation + response | sequential | 10 ms | 15 ms | - |
| **Total** | | | **340 ms** + 60 ms headroom | client deadline 400 ms |

Rules applied: sequential hops add; parallel hops cost the slowest member (at the
request percentile, which is worse than any single member's p99); headroom absorbs
variance and growth.

## Measuring

Raw samples beat pre-aggregated averages. Export durations from access logs, traces or
load-test output and run:

```bash
python3 scripts/latency_report.py samples.txt --budget p95=250 --budget p99=400
python3 scripts/latency_report.py access.csv --csv-column duration_ms --budget p99=400 --fanout 3
k6 run --summary-export=summary.json script.js   # k6 thresholds can also enforce p(99)
```

The script prints count, mean, p50/p90/p95/p99/p99.9/max (nearest-rank), exits 1 when
a budget is exceeded, warns when there are too few samples for tail percentiles (under
1,000), and with `--fanout N` shows what share of requests would hit at least one call
slower than each per-call percentile.

- Prometheus histograms: `histogram_quantile(0.99, sum by (le) (rate(http_server_request_duration_seconds_bucket[5m])))`.
  Accuracy depends on bucket boundaries; put boundaries near your budget values.
- Never average p99s across instances or time windows; aggregate the histograms or raw
  data, then compute the percentile.

## Turning budgets into timeouts and retries

- Each hop's timeout ≥ its p99 budget (or p99.9) so normal slow calls succeed, but well
  below the caller's remaining budget so a retry still fits.
- Propagate deadlines, not fixed timeouts: gRPC deadlines, or a request-scoped deadline
  passed downstream (remaining = deadline - now - local overhead). Stop work when the
  deadline passes.
- Retries: at most one, only for idempotent calls, only if the remaining budget allows
  it, with jitter and a retry budget (e.g. ≤ 10% extra load). Retries at every layer
  multiply (3 layers x 3 attempts = 27 calls).
- Hedged requests (send a second request after the p95 delay, take the first answer)
  cut tails for idempotent reads at a few percent extra load.
- Timeout and retry mechanics (circuit breakers, bulkheads) belong to
  `$resilience-patterns`.

## Fixing hops that do not fit

| Problem | Options |
|---|---|
| Sequential calls that are independent | Parallelise |
| Wide fan-out with bad tail | Reduce N (batch endpoints), hedge, tolerate partial results, cache |
| One slow dependency on the critical path | Async it (queue, precompute), cache with TTL, serve stale |
| DB hop over budget | `$database-performance-triage` |
| GC or runtime pauses in tail | Runtime tuning (`$jvm-tuning`, `$go-pprof`, `$node-profiling`) |
| Cross-region hop | Co-locate, or move the call off the request path |
| High utilisation queueing | Scale out, shed load, rate-limit low-priority traffic |

## Hard rules

- Measure at the same point the budget is defined (edge vs service) and say which.
- Report sample counts with tail percentiles; p99.9 of 500 samples is a single request.
- Budget changes that alter production timeouts or retry counts are behavioural changes;
  roll out gradually and get the owning team's agreement.
- Load tests against shared or production environments need explicit approval.

## Verification

- Open-model load test at target throughput: end-to-end p99 within target, each hop
  within allocation (from traces), error rate unchanged.
- The script's budget checks pass on samples from the test, with ≥ 1,000 samples per
  endpoint for p99 claims.
- SLO alerts (`$slo-error-budgets`) reference the same percentile and threshold.

## Report template

```markdown
## Latency budget: <request> (target p99 <= 400 ms at edge, 600 rps)
Critical path (from trace): edge -> gateway -> checkout -> [cart | pricing | inventory] -> postgres
| Hop | Budget p99 | Measured p99 | Timeout | Status |
|---|---|---|---|---|
| pricing | 150 ms | 210 ms | 180 ms | over: cache price lists (TTL 60 s) |
End to end (k6 constant-arrival-rate 600 rps, 10 min, 360k samples): p50 120, p99 470 ms -> after fixes p99 360 ms
Fan-out risk: 3 parallel calls, per-call p99 => ~3% of requests hit a slow call
Retries: one retry for cart only (idempotent), only if > 150 ms of budget remains
```
