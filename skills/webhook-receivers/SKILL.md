---
name: webhook-receivers
description: Builds endpoints that receive third-party webhooks (Stripe, GitHub, Slack, Shopify, Standard Webhooks/Svix senders) correctly - raw-body signature verification with timestamp tolerance, fast 2xx acknowledgement, deduplication by event ID, asynchronous processing, out-of-order handling, secret rotation and replay. Includes an offline signature checker script. Use when adding a webhook endpoint, when signature verification fails, when events are processed twice or out of order, or when the provider reports timeouts and disables the endpoint.
license: MIT
---

# Webhook receivers

A webhook endpoint is done when it rejects anything not signed by the sender, answers
2xx within a couple of seconds, processes each event exactly once even though delivery
is at-least-once and unordered, and can replay any stored event after a bug fix.

## Workflow

```
- [ ] 1. Read the provider contract and existing handlers
- [ ] 2. Capture the raw body and verify the signature
- [ ] 3. Persist and deduplicate, then acknowledge
- [ ] 4. Process asynchronously and idempotently
- [ ] 5. Handle ordering, unknown types and failures
- [ ] 6. Test with real and forged payloads
```

### 1. Read the contract

- Check `AGENTS.md` and any existing webhook routes. Prefer extending one shared
  receiver pattern over a new ad hoc handler per provider.
- From the provider docs, record: signature header and algorithm, what exactly is
  signed, timestamp tolerance, retry schedule, response timeout, event ID field and
  whether the provider SDK has a verify helper. Fetching docs needs network; if it is
  off, use the table below and the SDK already in the lockfile.

| Sender | Header | Signed content | Encoding |
|---|---|---|---|
| Stripe | `Stripe-Signature: t=...,v1=...` | `{t}.{raw body}` | hex HMAC-SHA256 |
| GitHub | `X-Hub-Signature-256: sha256=...` | raw body | hex HMAC-SHA256 |
| Slack | `X-Slack-Signature: v0=...` + `X-Slack-Request-Timestamp` | `v0:{ts}:{raw body}` | hex HMAC-SHA256 |
| Shopify | `X-Shopify-Hmac-Sha256` | raw body | base64 HMAC-SHA256 |
| Standard Webhooks (Svix and others) | `webhook-id`, `webhook-timestamp`, `webhook-signature: v1,...` | `{id}.{ts}.{raw body}` | base64 HMAC-SHA256, secret is base64 after `whsec_` |

### 2. Raw body and verification

Signatures cover the exact bytes sent. Any JSON parse-and-reserialize step breaks them.

| Framework | Get raw bytes |
|---|---|
| Express | `app.post('/webhooks/stripe', express.raw({ type: 'application/json' }), handler)` registered before any global `express.json()` touches that route |
| Next.js App Router | `const raw = await request.text()` in the route handler |
| Fastify | register a content-type parser with `parseAs: 'buffer'` for the webhook route |
| FastAPI / Starlette | `raw = await request.body()` |
| Django | `request.body` in a `@csrf_exempt` view |
| Rails | `request.raw_post` in a controller that skips CSRF verification |
| Go | `io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))` |

Use the provider SDK's verifier when available (`stripe.webhooks.constructEvent`,
`@octokit/webhooks` `verify`, the `standardwebhooks` libraries). Otherwise:

```python
import hashlib, hmac, time

def verify_stripe(raw: bytes, header: str, secret: str, tolerance: int = 300) -> bool:
    parts = [p.split("=", 1) for p in header.split(",") if "=" in p]
    ts = next((v for k, v in parts if k == "t"), None)
    sigs = [v for k, v in parts if k == "v1"]
    if not ts or not sigs or abs(time.time() - int(ts)) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in sigs)
```

Rules:

- Compare with a constant-time function (`hmac.compare_digest`, `crypto.timingSafeEqual`).
- Enforce the timestamp tolerance (typically 5 minutes) to block replays.
- During secret rotation accept either the old or new secret, then drop the old one.
- Reject invalid signatures with 400 or 401 and log the event ID and reason, never the
  secret or full payload.
- Cap body size (1 MB is generous for most providers).

To debug a failing signature offline, save the exact received body and run:

```bash
WEBHOOK_SECRET='whsec_...' python3 scripts/verify_signature.py \
  --scheme stripe --body-file captured_body.json --signature 't=1700000000,v1=...'
```

It supports `stripe`, `github`, `slack` (`--timestamp`), `shopify` and `standard`
(`--id`, `--timestamp`), exits 0 when valid, prints expected vs received with hints
(trailing newline, pretty-printed body, wrong environment secret), and with `--sign`
produces headers for test fixtures. Pass `--now` when checking old captures.

### 3. Persist, dedupe, acknowledge

```sql
CREATE TABLE webhook_events (
  provider     text        NOT NULL,
  event_id     text        NOT NULL,
  event_type   text        NOT NULL,
  payload      jsonb       NOT NULL,
  received_at  timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  attempts     int         NOT NULL DEFAULT 0,
  last_error   text,
  PRIMARY KEY (provider, event_id)
);
```

```ts
const inserted = await db.query(
  `INSERT INTO webhook_events (provider, event_id, event_type, payload)
   VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING RETURNING event_id`,
  ['stripe', event.id, event.type, event],
);
if (inserted.rowCount === 1) await queue.add('process-webhook', { provider: 'stripe', eventId: event.id });
return res.sendStatus(200); // duplicate deliveries also get 200
```

- Respond within the provider timeout (Slack expects about 3 s, many others 10-30 s);
  aim for under 1 s. Never call slow third-party APIs before responding.
- If the insert itself fails, return 5xx so the provider retries.
- Use the provider's event ID (`webhook-id` header, `event.id`, GitHub
  `X-GitHub-Delivery`). If none exists, hash the raw body.

### 4. Process asynchronously

- A worker loads the stored event, performs the side effects, and sets `processed_at`
  in the same transaction as the business write. The primary key already guarantees one
  stored copy; the `processed_at` check guarantees one processing.
- Make handlers idempotent at the business level as well (upserts keyed by the
  provider's object ID), because a worker can crash after the side effect.
- Route by `event_type` with an explicit map; unknown types are stored and marked
  ignored, never errors.

### 5. Ordering and failures

- Delivery order is not guaranteed. For state-bearing objects, either compare the
  object's own version or timestamp before applying, or treat the event as a signal and
  fetch the current object from the provider API (needs network and credentials).
- "Thin" events (ID only) always require a fetch; "fat" events may still be stale.
- Retry processing failures with backoff in your own queue; do not rely on the provider
  re-sending, since you already returned 200.
- Replay: a command or admin action that re-enqueues stored events by ID or time range.
  Re-running after a bug fix is only safe because processing is idempotent.

## Gotchas

- Global body-parser middleware that runs before the webhook route makes every
  signature fail; the fix is route-level raw parsing, not disabling verification.
- Using the test-mode secret in production (or a secret from a different endpoint) is
  the most common cause of "all signatures invalid" after a deploy.
- Returning 4xx for events you do not handle makes some providers retry, then disable
  the endpoint; return 200 and ignore.
- Doing the work inline, then timing out, causes the provider to resend while the first
  attempt is still running, so the side effect happens twice.
- CSRF middleware, auth middleware and WAF bot rules often block webhook routes; exempt
  only the specific path, and rely on the signature for authentication.
- Logging full payloads leaks PII and payment data into log storage.

## Verification

- Unit tests: valid signature accepted; tampered body, wrong secret, stale timestamp
  and missing header rejected.
- Sending the same event twice produces one stored row and one side effect.
- Process two events for the same object in reverse order; final state is correct.
- End to end with the provider's tooling where available (for example
  `stripe listen --forward-to localhost:3000/webhooks/stripe`; needs network and a
  logged-in CLI, so ask before running it in the sandbox).

## Output template

```markdown
## Webhook receiver: <provider>
- Route: <path>, raw body via <mechanism>
- Verification: <SDK helper | manual HMAC>, tolerance <s>, rotation support <yes/no>
- Dedup key: <field>, storage <table>
- Ack time (p95): <ms>
- Processing: <queue/worker>, idempotent via <upsert key>
- Ordering strategy: <version compare | refetch>
- Replay: <command>
```
