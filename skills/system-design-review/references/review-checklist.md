# System design review: probes per pass

Use the probes for the passes that matter to the design under review. Each "no" or
"unknown" is a candidate finding; keep it only if you can attach a scenario or number.

## 1. Requirements fit
- Is every non-functional requirement written as a number (rps, p99, RPO/RTO, SLO)?
- Is any component sized for 100x the stated load with no growth reason?
- Are read and write paths treated separately where their ratios differ by 10x or more?

## 2. Capacity
- Peak vs average: is the peak factor stated (often 3-10x for consumer traffic)?
- Database: writes/s on the primary, largest table growth, index count on hot tables.
- Connections: pods x pool size vs database connection limit, at max autoscale.
- Queues: sustained producer rate vs consumer throughput; max backlog drain time.
- Hot keys or hot partitions: one tenant, one product, one celebrity user.
- Payload sizes: large messages through brokers or gateways with size limits.

## 3. Failure modes
- Every network call has an explicit timeout below the caller's own deadline.
- Retries use backoff with jitter, a retry budget, and only on idempotent operations.
- Circuit breakers or load shedding on dependencies that can slow down.
- Bulkheads: one slow dependency cannot exhaust a shared thread or connection pool.
- Single points of failure: one NAT gateway, one AZ, one Redis primary, one cron host.
- Dependency on a third party in the critical path: what is the degraded mode?
- Thundering herd after recovery: cache stampede, synchronized retries, reconnect storms.
- Poison messages: dead-letter queue, alerting, and a replay procedure.

## 4. Data
- Each dataset has exactly one owning service that writes it.
- Consistency model stated per flow: strong, read-your-writes, eventual (with bound).
- Dual writes (DB + broker, DB + cache, DB + search) are replaced by outbox or CDC.
- Idempotency keys on externally retried writes (payments, orders, webhooks).
- Backups exist, restores are tested, RPO/RTO stated and achievable.
- Schema migrations: expand/contract, online, reversible.
- Deletion and retention: GDPR erasure path through every copy, including events and logs.

## 5. Coupling
- Length of the longest synchronous chain on a user-facing path.
- Shared database between services (who can break whom with a migration?).
- Services that must deploy together are one service in practice.
- Chatty interactions: N calls per request where one batch call would do.

## 6. Security
- Trust boundaries drawn; every entry point authenticated and authorized.
- Service-to-service authentication (mTLS, signed tokens), not network location alone.
- Tenant isolation enforced in the data layer, not only in the UI.
- Secrets in a manager with rotation; none in images, env files or logs.
- PII and payment data flows mapped; encryption in transit and at rest.
- Abuse cases: rate limits, enumeration, expensive queries reachable anonymously.

## 7. Operability
- Golden signals (latency, traffic, errors, saturation) per service; SLO-based alerts.
- Distributed tracing across async boundaries (propagated context in messages).
- Deploys are gradual (canary or blue-green) with automated rollback triggers.
- Feature flags or kill switches for risky paths.
- Runbooks for the top three expected incidents.
- Configuration per environment is explicit; no hand-edited production state.

## 8. Cost
- Dominant cost line identified (compute, storage, egress, managed service fees).
- Cost per unit of business value (per order, per active user) estimated.
- Cross-AZ and cross-region traffic and NAT gateway charges counted.
- Log and metric volume (high-cardinality labels) estimated.
- Autoscaling has a max; a bug or attack cannot scale spend without bound.

## 9. Evolution
- A migration path from the current system exists and each step is shippable.
- Reversibility: which steps are one-way doors? Are they late in the plan?
- What has to change at the next 10x, and is that change cheap to make later?
- Decisions that need ADRs are identified.
