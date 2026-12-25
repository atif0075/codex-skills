---
name: structured-logging
description: Designs and retrofits structured application logs - one JSON object per line, a stable field schema, honest severity levels, request and trace correlation IDs, and redaction of secrets and personal data - using pino, structlog, Go log/slog, Logback with logstash-logback-encoder or Serilog. Use when logs are unsearchable printf strings, when adding request IDs or trace_id to logs, when choosing log levels, when log volume or cost is too high, or when reviewing logging code for leaked tokens or PII.
license: MIT
---

# Structured logging

Done well means: every line is one machine-parseable event with the same core fields,
any request can be followed across services by one ID, levels mean something an
on-call engineer can filter on, and no secret or personal identifier ever reaches the
log pipeline.

## Before changing anything

1. Read `AGENTS.md` and find the existing logger: `rg -n "getLogger|pino\(|structlog|slog\.|LoggerFactory|Log\.Logger" -g '!**/node_modules/**'`.
2. Find where logs go: stdout collected by an agent (Kubernetes, ECS, systemd), files,
   or a vendor SDK. Containers should log to stdout; the platform ships it.
3. Find who reads them: Loki, Elasticsearch/OpenSearch, CloudWatch, Datadog. Field names
   should match what that backend indexes or maps (ECS for Elastic, OTel names for
   OTLP pipelines).
4. Grep for existing correlation: `rg -n "request_id|requestId|trace_id|X-Request-ID"`.
   Extend what exists rather than adding a second ID.

## Field schema

Pick one schema per organisation and write it down (in `AGENTS.md` or a logging doc).
Default core fields:

| Field | Example | Notes |
|---|---|---|
| `timestamp` | `2026-03-14T09:26:53.589Z` | RFC 3339 UTC with milliseconds; never local time |
| `level` | `error` | lowercase string from the fixed set below |
| `message` | `payment declined` | constant text; no interpolated IDs |
| `service` | `checkout-api` | matches OTel `service.name` |
| `env` / `version` | `prod`, `2026.03.1` | from deploy metadata, not code |
| `trace_id`, `span_id` | 32 and 16 hex chars | from the active OTel span when tracing exists |
| `request_id` | `01HV...` | generated at the edge if no trace ID exists |
| `event` | `payment.declined` | dot-namespaced, stable name for queries and alerts |
| `error.type`, `error.message`, `error.stack` | | only on failures |
| `duration_ms` | `184` | numbers as numbers, never `"184ms"` |

Rules: keep the message constant and put variables in fields
(`{"message":"order created","order_id":"o_123"}`, not `"order o_123 created"`), so
grouping and counting work. Use snake_case or dotted keys consistently; never mix
`userId` and `user_id`. Never reuse a key with different types (`status` as both
`200` and `"ok"` breaks Elasticsearch mappings).

## Levels

| Level | Means | Who acts |
|---|---|---|
| `error` | A request or job failed and the user/caller saw it, or data is at risk | Someone should look; often counted by alerts |
| `warn` | Degraded but handled: retry succeeded, fallback used, limit approaching | Reviewed in aggregate |
| `info` | Business-significant state change: started, order placed, job finished | Default production level |
| `debug` | Developer detail for diagnosis | Off in production; enable per service or per request |

Hard rules: log an exception once, at the boundary that handles it, not at every layer
that rethrows. A 404 or a validation failure from a client is `info` or `warn`, not
`error`. Never log at `error` inside a retry loop that may still succeed.

## Implementation by stack

Node (pino, JSON to stdout by default):

```js
import pino from 'pino';
export const log = pino({
  level: process.env.LOG_LEVEL ?? 'info',
  base: { service: 'checkout-api', env: process.env.APP_ENV, version: process.env.APP_VERSION },
  timestamp: pino.stdTimeFunctions.isoTime,
  formatters: { level: (label) => ({ level: label }) },
  redact: { paths: ['req.headers.authorization', 'req.headers.cookie', '*.password', '*.token'], censor: '[REDACTED]' },
});
// per request: const reqLog = log.child({ request_id, trace_id });
```

Python (structlog over stdlib):

```python
import logging, structlog

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.dict_tracebacks,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
)
log = structlog.get_logger(service="checkout-api")
# middleware: structlog.contextvars.bind_contextvars(request_id=rid, trace_id=tid)
```

Go (standard library `log/slog`):

```go
logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo}))
logger = logger.With("service", "checkout-api", "version", version)
logger.InfoContext(ctx, "order created", "order_id", id, "duration_ms", ms)
```

Java: Logback with `net.logstash.logback.encoder.LogstashEncoder` and MDC for
`request_id`/`trace_id`. .NET: Serilog with `CompactJsonFormatter`, or
`builder.Logging.AddJsonConsole()`. Adding a dependency needs network; ask before
installing in a sandbox with network off.

## Correlation IDs

1. At the edge (gateway or first service), accept an incoming `traceparent` (W3C) or
   `X-Request-ID`; generate one if absent. Do not trust arbitrary client-supplied IDs
   for anything except correlation; cap length and charset.
2. Bind the ID into request-scoped context (`AsyncLocalStorage`, `contextvars`,
   `context.Context`, MDC) so every log line in that request carries it without
   passing it by hand.
3. Propagate on every outbound call and message: HTTP headers, queue message
   attributes, job payload metadata. Background jobs log the ID of the request that
   enqueued them.
4. Return the ID in the response header so a user's bug report can quote it.
5. When OpenTelemetry is present, log `trace_id`/`span_id` from the active span
   instead of inventing a parallel ID; the OTel logging bridges for each language do
   this automatically.

## Redaction and safety

- Deny by default: log explicit fields, never whole request bodies, headers, ORM
  objects or `config`. A `toJSON` on a user object will eventually include a new
  sensitive column.
- Redact at the logger (pino `redact`, a structlog processor, a slog `ReplaceAttr`)
  so one place enforces it. Pipeline-side scrubbing is a second line, not the first.
- Never log: passwords, tokens, API keys, session cookies, full card numbers, national
  IDs, full email bodies. Hash or truncate user identifiers if the logs are widely
  accessible and the use case allows.
- Escape or encode user input; JSON encoding prevents forged log lines from embedded
  newlines, plain text logging does not.

## Volume and cost

- Do not log per-iteration inside hot loops; aggregate and log once with a count.
- Drop health-check and readiness-probe access logs at the source.
- Sample high-volume success logs (for example 1 in 100 `info` access lines) but never
  sample `warn`/`error`.
- A metric answers "how many"; a log answers "what happened to this one". If a log
  exists only to be counted, emit a counter instead.

## Checklist

- [ ] One logger configured once; JSON to stdout in production, pretty output only in dev
- [ ] Core fields present on every line; message text constant
- [ ] Correlation ID bound per request and propagated to outbound calls and jobs
- [ ] Levels follow the table; each exception logged once
- [ ] Redaction configured and tested with a fake secret
- [ ] Noise sources (probes, loops) removed or sampled

## Verification

Capture real output and check it mechanically:

```bash
LOG_LEVEL=debug npm start 2>&1 | head -200 > /tmp/sample.jsonl   # or the service's run command
python3 scripts/check_logs.py /tmp/sample.jsonl --require timestamp,level,message,service
python3 scripts/check_logs.py /tmp/sample.jsonl --require timestamp,level,message --require-one trace_id,request_id
```

The script (standard library only) reports lines that are not JSON, missing required
fields, unknown level values, fields whose type changes between lines, and values that
look like secrets (bearer tokens, AWS keys, JWTs, card-like numbers, emails). It exits 1
on any finding. Also add a unit test that logs a fake password through the real logger
and asserts it is redacted.

## Output

When reporting a logging change, include: the schema table as adopted, an example line
before and after, where correlation is bound and propagated, the redaction list, and
the result of `check_logs.py` on captured output.

## Gotchas

- Logging libraries that buffer asynchronously (pino transports, async appenders) lose
  the last lines on crash unless flushed on exit; pino writes synchronously to stdout by
  default, keep it that way unless throughput demands otherwise.
- Multi-line stack traces in plain text become many separate events in the collector.
  JSON keeps the stack in one field.
- `print`/`console.log` calls bypass the logger and its redaction; grep for them.
- Child loggers created per request are cheap; global mutable logger context is a race
  in concurrent servers.
