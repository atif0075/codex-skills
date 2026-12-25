# Versioning policy, header syntax and migration queries

## 1. What counts as breaking

Use this list verbatim in the policy unless the user's API has a documented reason to differ.

Breaking (requires a new version or a deprecation cycle):

- Removing or renaming an endpoint, method, request field, response field or header.
- Changing a field's type, format (e.g. integer id becomes string), units, or nullability
  from non-null to nullable in a response.
- Making an optional request field required, or adding a new required field.
- Tightening validation (shorter max length, narrower regex, new allowed-values check).
- Changing status codes for existing outcomes, or error body shape.
- Changing authentication, scopes, rate limits in a way that rejects previously valid calls.
- Changing pagination style, default page size, or default sort order.
- Changing the meaning of a value while keeping its shape (the most dangerous kind).

Not breaking, provided the policy tells consumers to tolerate them:

- Adding endpoints, optional request fields, response fields, response headers.
- Adding enum values in responses (only if the policy says clients must handle unknown
  values; otherwise treat as breaking).
- Loosening validation.
- Reordering JSON object keys.

## 2. Scheme comparison

| Scheme | Example | Strengths | Costs |
|---|---|---|---|
| Path | `/v2/orders` | Obvious in logs, docs, curl; CDN cache key by default | Coarse (whole API moves together) |
| Custom header | `Api-Version: 2026-10-01` | Fine-grained, per-consumer pinning | Invisible in URL logs unless logged; CDN needs `Vary` |
| Media type | `Accept: application/vnd.acme.v2+json` | REST-purist, per-resource | Hardest for consumers; tooling support uneven |
| Query param | `?version=2` | Easy to try | Easy to drop when URLs are rebuilt; pollutes caches |

When a header scheme is used behind a CDN, responses must carry `Vary: Api-Version` (or
whatever header carries the version), or the CDN will serve one version's body to another.

Date-pinned versioning pattern: store `pinned_version` on the API key at creation; requests
without a version header use the pinned one; consumers upgrade by sending a newer header,
then updating the pin in the dashboard. This makes the "who is on what" question a single
query on the key table plus traffic.

## 3. Header reference

### Deprecation (RFC 9745, published 2025)

```
Deprecation: @1798761599
```

- Value is a Structured Field Date: `@` plus integer Unix seconds.
- It may be in the past (already deprecated) or the future (will be deprecated).
- Send it on every response from the deprecated resource, including errors.

### Sunset (RFC 8594)

```
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
```

- HTTP-date (IMF-fixdate). After this time the resource is expected to become unresponsive.
- Sunset must not be earlier than the Deprecation date.
- Producing the string: JS `new Date(iso).toUTCString()`; Python
  `email.utils.format_datetime(dt, usegmt=True)`; Go `t.UTC().Format(http.TimeFormat)`.

### Link relations

```
Link: <https://developer.example.com/migrate/v1-to-v2>; rel="deprecation"; type="text/html"
Link: <https://developer.example.com/sunset-policy>; rel="sunset"; type="text/html"
```

`rel="deprecation"` is registered by RFC 9745; `rel="sunset"` by RFC 8594. Multiple `Link`
values may be comma-joined in one header or sent as separate header lines.

### CORS

```
Access-Control-Expose-Headers: Deprecation, Sunset, Link
```

### OpenAPI

```yaml
paths:
  /v1/orders:
    get:
      deprecated: true
      description: Deprecated on 2026-11-01, sunset 2026-12-31. See /migrate/v1-to-v2.
```

Generated SDKs (openapi-generator, oapi-codegen, openapi-typescript) surface `deprecated`
as language-level deprecation markers, which gives typed-language consumers a compiler
warning. Hand SDK regeneration to `$openapi-client-generation` if the API ships SDKs.

## 4. Problem body for brownout and sunset responses (RFC 9457)

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Deprecation: @1793491200
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://developer.example.com/migrate/v1-to-v2>; rel="deprecation"; type="text/html"

{
  "type": "https://developer.example.com/problems/version-retired",
  "title": "API version v1 is retired",
  "status": 410,
  "detail": "This was a scheduled brownout of API v1 (14:00-14:30 UTC). v1 will be switched off on 2026-12-31. Migrate to v2.",
  "instance": "/v1/orders"
}
```

Use 410 rather than 404 or 400. Some teams prefer 503 with `Retry-After` for brownouts so
retrying clients recover automatically after the window; that is acceptable but means
fewer consumers notice. Pick one with the user and write it in the policy.

## 5. Consumer migration queries

Save output in the same columns as `scripts/consumer_traffic.py --csv`:
`consumer,requests,share_pct,cumulative_pct,first_seen,last_seen,endpoints,error_pct,top_endpoints`
(compute `cumulative_pct` with a running `sum() OVER (ORDER BY requests DESC)` if needed).

### Postgres / generic SQL over an access-log table

```sql
-- old-version traffic by consumer, last 30 days
SELECT consumer_id,
       count(*)                                         AS requests,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_pct,
       min(ts)                                          AS first_seen,
       max(ts)                                          AS last_seen,
       count(DISTINCT route)                            AS endpoints,
       round(100.0 * count(*) FILTER (WHERE status >= 500) / count(*), 2) AS error_pct
FROM api_access_log
WHERE api_version = 'v1'
  AND ts >= now() - interval '30 days'
GROUP BY consumer_id
ORDER BY requests DESC;

-- daily trend for the dashboard
SELECT date_trunc('day', ts) AS day, api_version, count(*) AS requests,
       count(DISTINCT consumer_id) AS consumers
FROM api_access_log
WHERE ts >= now() - interval '90 days'
GROUP BY 1, 2
ORDER BY 1, 2;
```

### BigQuery

```sql
SELECT consumer_id,
       COUNT(*) AS requests,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct,
       MIN(ts) AS first_seen, MAX(ts) AS last_seen,
       COUNT(DISTINCT route) AS endpoints,
       ROUND(100 * COUNTIF(status >= 500) / COUNT(*), 2) AS error_pct
FROM `project.dataset.api_access_log`
WHERE api_version = 'v1'
  AND ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY consumer_id
ORDER BY requests DESC;
```

### PromQL (if the service exports a request counter with version and consumer labels)

```promql
# old-version request rate by consumer
topk(20, sum by (consumer) (rate(http_requests_total{api_version="v1"}[1h])))

# share of total traffic still on v1
sum(rate(http_requests_total{api_version="v1"}[1d]))
  / sum(rate(http_requests_total[1d]))
```

A consumer label is high-cardinality. Only add it if the number of consumers is in the
hundreds, not millions; otherwise use logs.

### CloudWatch Logs Insights (API Gateway access logs in JSON)

```
fields @timestamp, apiKeyId, resourcePath, status
| filter resourcePath like /^\/v1\//
| stats count(*) as requests, max(@timestamp) as last_seen by apiKeyId
| sort requests desc
| limit 100
```

API Gateway access logs only include `$context.identity.apiKeyId` if it is in the access
log format; check the stage's log format before relying on it.

## 6. Policy document skeleton

```markdown
# API versioning policy

## Scheme
Versions are expressed as <scheme>. Requests without a version use <default>.

## Breaking changes
<list from section 1>

## Support window
A version is supported for at least <N> months after its successor is generally available.

## Notice
Consumers receive at least <N> days notice before a version is switched off, via
response headers (Deprecation, Sunset, Link), the changelog, and email to the account owner.

## Brownouts
Before switch-off we run announced brownouts of increasing length. Each is announced at
least <N> days in advance at <URL>.

## After sunset
Retired versions return 410 Gone with a link to the migration guide for at least <N> days.
```
