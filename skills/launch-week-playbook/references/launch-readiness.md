# Launch traffic readiness and incident plan

## 1. Estimate the load (label it an estimate)

Inputs: current daily peak (requests/min, signups/hour), the biggest spike the product
has seen, and the user's own experience of traffic from the planned venues. Plan
capacity for a multiple of the highest credible estimate, and design graceful
degradation for anything beyond it. Record the assumption in `launch/plan.md`.

Critical paths to test, in order:

1. Landing page and docs (should be CDN-served; near-zero origin load).
2. Signup (including email verification and any third-party auth).
3. First-run: onboarding, the quickstart's API calls, creating the first object.
4. Login and session refresh.
5. Any free-tier operation that is expensive (builds, AI calls, file processing).

## 2. Load test

Use k6 (or the team's tool) against staging sized like production. Minimal k6 script:

```js
// scripts-k6/signup-flow.js
import http from 'k6/http';
import { check, sleep } from 'k6';
export const options = {
  stages: [
    { duration: '2m', target: 50 },
    { duration: '5m', target: 200 },
    { duration: '2m', target: 0 },
  ],
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<800'] },
};
export default function () {
  const email = `loadtest+${__VU}-${__ITER}-${Date.now()}@example.test`;
  const res = http.post(`${__ENV.BASE_URL}/api/signup`, JSON.stringify({ email, password: 'not-a-real-secret-123' }),
    { headers: { 'Content-Type': 'application/json' } });
  check(res, { 'signup 2xx': (r) => r.status >= 200 && r.status < 300 });
  sleep(1);
}
```

```bash
k6 run -e BASE_URL=https://staging.acme.dev scripts-k6/signup-flow.js
```

Use test email domains that do not deliver real mail, clean up test accounts afterwards,
and make sure the load test does not trigger real emails, payments or third-party
quotas. For more patterns see `$load-testing`.

Record per run: target load, p50/p95 latency, error rate, the first resource to
saturate (DB connections, CPU, queue, third-party rate limit), and the fix. Re-run after
fixes.

## 3. Hardening checklist

- [ ] Marketing site, docs and images cached at the CDN; cache headers verified with
      `curl -sI <url> | grep -i -E 'cache-control|age|x-cache'`.
- [ ] Origin autoscaling limits and DB connection pool sized for the target; read
      replicas or caching for hot reads.
- [ ] Background queues for email, webhooks and heavy work; queue depth alert.
- [ ] Rate limits on signup, login, password reset and free-tier APIs; bot protection on
      signup; per-account quotas on expensive operations.
- [ ] Third-party limits checked (email provider sending limits, auth provider, AI API
      quotas, payment provider) and raised in advance if needed.
- [ ] Feature flags as kill switches for heavy features; a "high demand" waitlist mode
      ready to turn on.
- [ ] Deploy freeze from T-3 except fixes; rollback tested.
- [ ] Backups verified recently; restore procedure known.

## 4. Monitoring for launch day

Dashboard (one screen): requests/min, error rate (5xx), p95 latency for signup and core
API, signup successes per 5 minutes, activation events per hour, queue depth, DB
connections/CPU, third-party error rates, and the venue posts' links for context.

Alerts with launch-specific thresholds:

| Signal | Example threshold | Action |
|---|---|---|
| Signup success drops | < 50% of the previous hour's rate while traffic is up | Page incident lead |
| 5xx rate | > 2% for 5 minutes | Page on-call |
| p95 latency on signup | > 2 s for 5 minutes | Investigate; consider kill switch |
| Queue depth | Growing for 15 minutes | Scale workers |
| Synthetic signup check | 2 consecutive failures | Page on-call |

Test each alert once before T0 by triggering it in staging or with a test notification.

## 5. Incident plan

Roles for the day (one person can hold two in a small team, never all three):

- **Incident lead**: decides, keeps the timeline, calls rollback or kill switch.
- **Fixer(s)**: investigate and change things.
- **Communicator**: status page, replies on venues, internal updates.

Pre-written messages (approve in advance):

```
Status page: We're seeing elevated errors on signup since <time UTC>. We're working on it
and will update within 30 minutes.

Venue reply: Thanks for flagging - we're getting more traffic than expected and signup is
failing for some people. Fix in progress; updates at <status page URL>.

Resolved: Signup is working again as of <time UTC>. Cause: <one line>. Sorry for the
trouble, and thanks for your patience.
```

Escalation: who can approve spending (scale-up), who can contact providers, phone
numbers in the incident channel topic. For running the incident itself, use
`$incident-command`; for the write-up afterwards, `$postmortem-writing`.

## 6. Abuse watch

Free tiers attract abuse right after launch. Watch for: bursts of signups from one IP
range or disposable domains, free-tier compute used for mining or spam, API keys
shared publicly. Have a rule for suspending accounts and a way to block patterns
quickly without a deploy.
