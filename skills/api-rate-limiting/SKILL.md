---
name: api-rate-limiting
description: Designs and implements API rate limits and quotas - token bucket, GCRA, sliding window and concurrency limiters, per-key and per-tenant policies, weighted costs, Redis-backed atomic counters, 429 responses with Retry-After and RateLimit headers, and gateway-level limits in NGINX or framework middleware. Use when adding rate limiting to an API, protecting login or expensive endpoints, enforcing plan quotas per tenant, fixing limits that leak under concurrency, or when clients ask how to back off correctly.
license: MIT
---

# API rate limiting

A rate limiter is right when it protects the system and fairly shares capacity between
tenants, decides atomically under concurrency, tells clients exactly when to retry, and
fails in a deliberate direction when its own store is down.

## Workflow

```
- [ ] 1. Identify what you are protecting and from whom
- [ ] 2. Choose the key, algorithm and limits
- [ ] 3. Choose the enforcement layer
- [ ] 4. Implement atomically
- [ ] 5. Return 429 with retry information
- [ ] 6. Observe, tune and document
```

### 1. What and whom

Read `AGENTS.md`, existing middleware, gateway config (NGINX, Envoy, API gateway,
Cloudflare) and any plan/billing definitions. Then classify the goal, because each needs
a different limiter:

| Goal | Limiter |
|---|---|
| Stop abuse and brute force (login, OTP, password reset) | Strict per-identifier + per-IP limits, long windows, no burst |
| Keep one tenant from starving others | Per-tenant token bucket sized from plan |
| Enforce a commercial quota (10k calls/month) | Quota counter with calendar windows, separate from burst limit |
| Protect an expensive endpoint (exports, AI calls, search) | Concurrency limit and/or weighted cost |
| Shield a fragile downstream | Client-side limiter or queue in front of that dependency |

Most APIs need two layers: a coarse per-IP limit at the edge and a per-tenant or
per-key limit in the application.

### 2. Key, algorithm, numbers

Key: the most specific authenticated identity available. API key or tenant ID for
authenticated traffic; IP (or IPv6 /64 prefix) only for anonymous traffic. Include the
route group when limits differ by endpoint: `rl:{tenant_42}:search`.

| Algorithm | Behavior | Use when |
|---|---|---|
| Token bucket / GCRA | Steady rate plus bounded burst | Default for API traffic |
| Sliding window counter | Smooth "N per window" with constant memory | Hourly/daily quotas |
| Fixed window | Simple counter per window, allows 2x bursts at boundaries | Monthly quotas, where boundary bursts do not matter |
| Sliding log (sorted set of timestamps) | Exact, memory grows with limit | Low limits needing exactness (5 logins per 15 minutes) |
| Concurrency limit | Caps in-flight requests | Long or expensive requests |

Sizing: start from measured traffic. Take p99 per-key request rate over a week, set the
sustained rate above it with headroom (2-3x), burst around 2-5 seconds of the sustained
rate, then verify that the sum of plausible concurrent tenants fits system capacity.
Weighted costs (a bulk endpoint costs 10 tokens) are fairer than separate limits per
endpoint.

### 3. Enforcement layer

| Layer | Strength | Limit |
|---|---|---|
| CDN/WAF/edge | Absorbs floods before they reach you | Coarse identity (IP), little business context |
| Reverse proxy (NGINX `limit_req`, Envoy) | Cheap, fast | Per-instance unless using a global rate-limit service |
| Application middleware with shared store (Redis) | Knows tenant, plan, cost | Adds a store round trip per request |
| In-process (`golang.org/x/time/rate`, memory stores) | No network | Per instance only; limits multiply by replica count |

NGINX edge limit:

```nginx
limit_req_zone $binary_remote_addr zone=api_ip:10m rate=20r/s;

server {
  location /api/ {
    limit_req zone=api_ip burst=40 nodelay;
    limit_req_status 429;
  }
}
```

Framework options, prefer them before writing your own: `express-rate-limit` with a
Redis store (`standardHeaders` option controls header style), `@fastify/rate-limit`,
Rails `rate_limit to:, within:` in controllers (7.2+) or Rack::Attack, Django
`django-ratelimit`, ASP.NET Core `AddRateLimiter` (fixed, sliding, token bucket,
concurrency policies), Spring with Bucket4j. Installing a new package may need network
and approval in the sandbox.

### 4. Implement atomically

- The decision (read, compute, write) must be one atomic operation. Application code
  that does `GET` then `SET` lets concurrent requests all pass.
- With Redis, use a single Lua script per decision, one key per decision (cluster-safe;
  use hash tags like `{tenant_42}` if multiple keys must co-locate), and server time
  from `TIME`.
- For ready-to-use token bucket, GCRA, sliding window and concurrency scripts, read
  [references/redis-lua.md](references/redis-lua.md) when no maintained library fits.
- Decide failure mode explicitly when the store is unreachable: fail open (allow, log,
  alert) for general API traffic; fail closed for login/OTP endpoints where abuse is the
  bigger risk. Put a short timeout (tens of milliseconds) on the limiter call.

### 5. Respond correctly

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 7
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 7

{"type":"https://api.example.com/problems/rate-limited","title":"Rate limit exceeded",
 "status":429,"detail":"Search is limited to 100 requests per minute for your plan."}
```

- `Retry-After` (seconds or HTTP-date) is the standard signal; always send it with 429.
- The IETF `RateLimit` / `RateLimit-Policy` header fields are still a draft and their
  syntax changed between revisions. Either pin to one draft revision and document it,
  or keep the widely understood `X-RateLimit-*` trio. Document whether `Reset` is
  seconds-until or an epoch timestamp; clients guess wrong otherwise.
- Send limit headers on successful responses too so clients can pace themselves.
- Quota exhaustion (monthly plan) is still 429, with a body that says it is a quota and
  when it resets; 402/403 confuse SDK retry logic.
- Overload protection unrelated to a client's own usage is 503 with `Retry-After`.

### 6. Observe and document

- Emit a metric for every decision: `ratelimit_decisions_total{policy, result}`. Alert
  when a single tenant's denials spike or when overall denials exceed a few percent.
- Log denied requests with key and policy (not the full request) at sampled rates.
- Publish limits per plan and the backoff contract (honor `Retry-After`, exponential
  backoff with jitter otherwise).
- Provide a shadow mode (log would-deny without denying) for rollout; run it for a week
  on production traffic before enforcing new limits.

## Gotchas

- Behind a load balancer, `req.ip` is the proxy unless trusted-proxy settings are
  configured; every client then shares one bucket. Trust only your own proxy hops; never
  read `X-Forwarded-For` blindly, attackers set it.
- In-memory limiters multiply by replica count and reset on deploy.
- Per-IP limits punish users behind carrier-grade NAT and corporate proxies; prefer
  authenticated keys wherever possible.
- Counting rejected requests against the bucket lets a misbehaving client lock itself
  out forever; usually only count admitted requests (except for brute-force limiters).
- Clock skew between app servers breaks limiters that use client-side timestamps; use
  the store's clock.
- Retries from your own SDK without jitter synchronise into waves exactly at `Reset`.

## Verification

- Unit test the algorithm with a fake clock: exact burst size, denial after burst,
  refill after waiting, correct `Retry-After`.
- Concurrency test: fire 2x the limit in parallel (for example `xargs -P 50 curl`) and
  confirm admitted count equals the limit, not more.
- Integration test against real Redis (testcontainers or a local instance) that two
  app instances share one budget.
- Stop Redis in a test environment and confirm the chosen fail-open/closed behavior.

## Output template

```markdown
## Rate limit policy
| Policy | Key | Algorithm | Limit | Burst | Layer | Store-down behavior |
|---|---|---|---|---|---|---|
| api-default | api key | GCRA | 100/min | 20 | app (Redis) | fail open |
| login | email + IP | sliding log | 5/15 min | 0 | app (Redis) | fail closed |

- Headers sent: <list>
- Rollout: shadow mode from <date>, enforce on <date>
- Metrics and alerts: <names>
```
