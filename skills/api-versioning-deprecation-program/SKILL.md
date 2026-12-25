---
name: api-versioning-deprecation-program
description: Runs a full API versioning and deprecation program for a public HTTP API - writes a versioning policy, measures who still calls the old version from real access logs, ships RFC 9745 Deprecation and RFC 8594 Sunset headers, publishes a changelog and migration guide, schedules escalating brownouts, and tracks consumer migration until the old version can be switched off with evidence. Use when the user says "we need to retire v1", "add API versioning", "deprecate this endpoint", "how do we sunset the old API", "who is still on v1", "plan a brownout", or is about to ship a breaking change to a public or partner API.
license: MIT
---

# API Versioning & Deprecation

Done well means: the API has a written versioning policy that engineers and consumers can
both read; every response from the deprecated version carries correct `Deprecation`,
`Sunset` and `Link` headers; a named list of consumers still on the old version exists,
measured from real traffic and refreshed on a schedule; each of those consumers has been
contacted with a migration guide; brownouts ran on a published calendar; and the old
version is switched off only when measured traffic is at or below the agreed threshold.
The program ends with `templates/report.md` filled in from log output, not from memory.

## Before you start

Collect these before running anything. Ask the user for whatever is missing.

| Input | Why it matters | Where it usually lives |
|---|---|---|
| How versions are expressed today (URL path, header, media type, query param, none) | Decides header placement and routing changes | Router config, gateway config, OpenAPI `servers` |
| Access logs or gateway analytics covering at least 30 days | Consumer list and traffic share | ALB/CloudFront logs, nginx, API gateway, Datadog/Elastic, warehouse table |
| How a consumer is identified (API key id, OAuth client id, account id) | Without it you cannot contact anyone | Auth middleware, gateway key table |
| Contact channel per consumer (account owner email, partner manager) | Migration outreach | CRM, developer portal |
| What breaks between old and new version | Migration guide content | OpenAPI diff, changelog, PR history |
| Contractual or SLA commitments on notice periods | Sets the minimum sunset date | Terms of service, partner contracts |

Hard stop conditions. Do not proceed without explicit user confirmation for:

- Deploying header or routing changes to production.
- Any brownout (intentional error responses) against production traffic.
- The final switch-off, or deleting old-version code paths.
- Sending email or posting notices to external consumers. Draft them; a human sends them.
- A sunset date shorter than any contractual notice period. Legal or account management
  must confirm the date; this skill does not interpret contracts.

Read `AGENTS.md` first for the build, test and deploy commands and use them.

## Phase 1 - Discover the current surface

```
- [ ] Find how requests are routed to versions today
- [ ] List every endpoint per version (from OpenAPI or the router)
- [ ] Find where the consumer identity is resolved
- [ ] Find where access logs go and what fields they carry
- [ ] Record existing docs: changelog, deprecation notices, status page
```

Commands that usually find the routing and spec quickly:

```bash
rg -n --hidden -g '!node_modules' -e '"/v[0-9]+' -e "'/v[0-9]+" -e 'api[-_]version' -e 'Accept-Version' .
rg -n -g '*.{yaml,yml,json}' -e '^openapi:' -e '"openapi":' .
rg -n -e 'Deprecation' -e 'Sunset' -e 'X-API-Warn' .
```

If two OpenAPI files exist (one per version), diff them structurally. `oasdiff` is the
usual tool:

```bash
# breaking changes between the old and new spec
oasdiff breaking openapi-v1.yaml openapi-v2.yaml --format text
oasdiff changelog openapi-v1.yaml openapi-v2.yaml --format markdown > changes-v1-v2.md
```

If there is no spec, generate the endpoint list from the router (framework route dump such
as `rails routes`, `php artisan route:list`, `python manage.py show_urls` with
django-extensions, or a grep over route decorators) and save it to `api-surface.txt`.

Exit gate: you can name the versioning scheme, the field that identifies a consumer, and
the log source you will analyse. Do not continue until all three are known.

## Phase 2 - Write the versioning policy

Read `references/policy-and-headers.md` before writing. It covers scheme selection,
what counts as breaking, and exact header syntax.

Decision table for the scheme, when the API has none yet:

| Situation | Choose | Reason |
|---|---|---|
| Public REST API, many unknown consumers, caching via CDN | URL path major version (`/v2/`) | Visible in logs, cache keys and docs; trivially routable |
| Partner API, few consumers, frequent small breaking changes | Date-based header (`Api-Version: 2026-10-01`) pinned per key | Lets each consumer upgrade on their schedule |
| Hypermedia API with content negotiation already in place | Media type parameter (`application/vnd.acme+json; version=2`) | Fits existing negotiation |
| Internal API with one consumer team | Usually no versioning; coordinate deploys | Versioning cost exceeds benefit |

If the API already has a scheme, keep it. Changing schemes is itself a breaking change.

The policy document (`docs/api/versioning-policy.md` or wherever docs live) must state:

1. The scheme and the default version when none is specified.
2. What is breaking (removing or renaming a field, endpoint or enum value; tightening
   validation; changing types, status codes, auth or pagination) and what is not
   (adding optional fields, endpoints, response fields, enum values only if consumers
   were told to tolerate unknown values).
3. Minimum support window after a successor is GA, and minimum notice before sunset.
   Pick numbers with the user; write them as numbers, never "reasonable notice".
4. How deprecation is signalled: headers, changelog, email, dashboard.
5. Brownout policy: that brownouts will happen, how far in advance they are announced.
6. Where consumers find their own usage (if you expose it).

Exit gate: the user has approved the policy text, including the support window and
notice period numbers.

## Phase 3 - Measure traffic by consumer

This is the evidence that drives every later decision. Export at least 30 days of access
logs (longer if consumers run monthly batch jobs) and run:

```bash
python3 scripts/consumer_traffic.py \
  --format jsonl --consumer-field api_key_id --path-field path \
  --time-field timestamp --status-field status \
  --target-version v1 \
  --csv out/v1-consumers.csv --markdown out/v1-consumers.md \
  logs/2026-09-*.jsonl.gz
```

Options worth knowing (`--help` lists all):

- `--format combined` parses nginx/Apache combined logs; use `--consumer-from ua` when
  user agent is the only identity available, and treat that list as approximate.
- `--version-field api_version` when the version is a logged header or field rather than
  in the path. Otherwise the version is taken from the path with `--version-regex`.
- `--csv-input` with the same field flags reads a warehouse export.

The script prints, per consumer on the target version: request count, share of target
traffic, first and last seen, distinct endpoints, error rate, and the top endpoints. It
also prints the version split of all traffic. Endpoint paths are normalised (numeric ids,
UUIDs and long hex tokens become `{id}`) so endpoints group correctly.

If logs live in a warehouse, run the equivalent SQL from
`references/policy-and-headers.md` (section "Consumer migration queries") and save the
output in the same CSV shape so later runs are comparable.

Classify every consumer on the old version:

| Class | Rule | Action |
|---|---|---|
| Active, high volume | Top consumers covering 80% of old-version requests | Named outreach, offer migration help |
| Active, low volume | Seen in last 7 days, outside the top set | Email + headers |
| Dormant | Last seen more than 30 days ago | Email once; brownouts will surface them |
| Unidentified | No consumer id (anonymous, broken keys) | Brownouts and docs only; record count |

Exit gate: `out/v1-consumers.csv` exists, every top consumer has a known owner or an
explicit "unknown owner" note, and the baseline numbers (total old-version requests per
day, consumer count) are written into the report draft.

## Phase 4 - Plan the timeline

Build the calendar backwards from the sunset date the user approved. A typical shape,
to be adjusted to the notice period in the policy:

| Milestone | Relative date | Gate to pass |
|---|---|---|
| Successor GA, migration guide published | T0 | Guide reviewed, new version passes contract tests |
| Deprecation headers live on old version | T0 | Header tests pass |
| Announcement to all consumers | T0 to T0 + 1 week | Human sent it |
| Brownout 1 (short, low traffic hour) | Sunset minus about 8 weeks | Announced at least 2 weeks prior |
| Brownout 2 (longer) | Sunset minus about 4 weeks | Old traffic trend reviewed |
| Brownout 3 (longest, business hours) | Sunset minus about 2 weeks | Top consumers confirmed migrated or exempted |
| Sunset (old version returns 410) | Sunset date | Traffic at or below threshold for 7 days |
| Code removal | Sunset plus one release cycle | No traffic, no rollbacks needed |

The relative dates are a starting point, not a rule; scale them to the policy's notice
period. Write the actual dates into the report and the changelog.

Agree a numeric switch-off threshold with the user, for example "under 0.5% of total
API requests and no top-20 consumer present for 7 consecutive days". Without a number,
the switch-off decision becomes a negotiation every week.

## Phase 5 - Ship the signals

### 5a. Headers

Header syntax must be exact. From RFC 9745 and RFC 8594:

```
Deprecation: @1793491200
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://developer.example.com/migrate/v1-to-v2>; rel="deprecation"; type="text/html"
```

`Deprecation` is a Structured Field Date (an `@` followed by Unix seconds) giving when the
resource was or will be deprecated. `Sunset` is an HTTP-date. Never put `true` in
`Deprecation`; that was an older draft.

Express middleware example:

```js
// middleware/deprecation.js
const DEPRECATED_AT = Math.floor(Date.parse('2026-11-01T00:00:00Z') / 1000);
const SUNSET = new Date('2026-12-31T23:59:59Z').toUTCString();
const GUIDE = 'https://developer.example.com/migrate/v1-to-v2';

export function deprecateV1(req, res, next) {
  res.set('Deprecation', `@${DEPRECATED_AT}`);
  res.set('Sunset', SUNSET);
  res.append('Link', `<${GUIDE}>; rel="deprecation"; type="text/html"`);
  next();
}
// app.use('/v1', deprecateV1, v1Router);
```

FastAPI / Starlette example:

```python
from datetime import datetime, timezone
from email.utils import format_datetime

DEPRECATED_AT = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())
SUNSET = format_datetime(datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc), usegmt=True)
GUIDE = "https://developer.example.com/migrate/v1-to-v2"

@app.middleware("http")
async def deprecation_headers(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/v1/"):
        response.headers["Deprecation"] = f"@{DEPRECATED_AT}"
        response.headers["Sunset"] = SUNSET
        response.headers.append("Link", f'<{GUIDE}>; rel="deprecation"; type="text/html"')
    return response
```

If the API sits behind a gateway (Kong, Envoy, API Gateway, Cloudflare), adding headers at
the gateway is fine, but the test below must hit the real path through the gateway.

If browser clients call the API cross-origin, add the headers to
`Access-Control-Expose-Headers`, otherwise client code cannot read them.

Write a test that fails without the headers:

```python
def test_v1_carries_deprecation_headers(client):
    r = client.get("/v1/widgets")
    assert r.headers["Deprecation"].startswith("@")
    assert r.headers["Sunset"].endswith("GMT")
    assert 'rel="deprecation"' in r.headers["Link"]

def test_v2_has_no_deprecation_headers(client):
    assert "Deprecation" not in client.get("/v2/widgets").headers
```

Mark the old operations in the OpenAPI spec with `deprecated: true` so generated SDKs
and docs show it.

### 5b. Changelog and migration guide

Use `references/brownout-and-comms.md` for the migration guide outline and the
announcement drafts. The guide must contain a field-by-field mapping table, one request
and response example per changed endpoint in both versions, and the dates. Hand off
changelog formatting to `$changelog-writing` if the repo has no changelog convention.

### 5c. Consumer migration dashboard

Create a saved query or dashboard panel showing old-version requests per day by consumer
(queries for SQL warehouses, PromQL and Logs Insights are in
`references/policy-and-headers.md`). Re-run `scripts/consumer_traffic.py` weekly and keep
each CSV under `out/weekly/YYYY-MM-DD.csv`; the report compares the first and last.

Exit gate: headers verified on a deployed non-production environment with `curl -sI`,
the guide is published (or ready to publish) and the dashboard query returns data.

```bash
curl -sI https://staging-api.example.com/v1/widgets | grep -iE '^(deprecation|sunset|link):'
```

## Phase 6 - Brownouts

A brownout returns an error for old-version requests for a short, announced window so
dormant and unidentified consumers notice before the real switch-off. Read
`references/brownout-and-comms.md` for the response body and the rollout mechanics.

Rules:

- Gate the brownout behind a runtime flag (feature flag service or config) so it can be
  stopped in seconds without a deploy. Hand flag wiring to `$feature-flags` if needed.
- Return `410 Gone` with a JSON problem body (RFC 9457) that links the migration guide.
  Keep the deprecation headers on the error response.
- Exempt allowlisted consumers (those with a signed extension) by consumer id, not by IP.
- Log every brownout response with the consumer id; that log is the list of consumers
  who were still live and unaware.
- Announce each window in advance, run it on time, and record the start and end.

After each brownout, rerun the traffic script for the 7 days after the window and compare
with the 7 days before. New consumer ids that appear in the brownout log but not in your
outreach list go to the top of the contact queue.

Exit gate per brownout: the window ran as announced, it was ended by the flag (not a
deploy), and the post-window CSV is saved.

## Phase 7 - Switch off

Do not switch off until:

- Old-version traffic has been at or below the agreed threshold for the agreed number of
  consecutive days (show the numbers).
- Every top consumer is either migrated (seen on the new version, absent on the old) or
  has a written exception with an end date.
- The user explicitly confirms the switch-off.

Switch-off is a routing change to return `410 Gone` permanently, behind the same flag.
Keep the 410 handler and headers for at least one notice period so late callers get a
clear error. Remove old-version code in a separate, later change once the 410 traffic is
negligible, so rollback stays a flag flip.

## Phase 8 - Proof

Fill `templates/report.md`. Every number must come from a script run or a dashboard
query whose output is saved in `out/`. Required evidence:

- Baseline and final consumer CSVs, with request counts and consumer counts.
- Header verification output (`curl -sI` lines) and the test names that enforce it.
- Brownout log: windows, durations, error responses served, new consumers discovered.
- Switch-off decision: the threshold, the measured value, the date, who confirmed.
- Remaining exceptions and their end dates.

If the program is not finished (for example, waiting on a sunset date months away),
fill the report up to the current phase and list the next scheduled action with its date.

## Pitfalls

- Measuring only by IP or user agent. Shared NAT and SDK user agents merge many consumers
  into one row; you then contact nobody. Find the real consumer identity first.
- Using a 7-day log window. Monthly invoicing jobs and quarterly reports call once a
  month; they surface on sunset day as an outage. Use 30 days minimum, 90 when possible.
- Writing `Deprecation: true` or a human date. Clients that parse RFC 9745 will ignore it.
- Forgetting `Access-Control-Expose-Headers` so browser SDKs never see the headers.
- Brownouts deployed as code changes. If it takes a deploy to stop, it is an outage.
- Returning 404 at sunset. A 404 looks like a client bug; 410 plus a problem body with the
  guide link tells the caller what happened.
- Treating "added a required request field" or "new enum value in a response" as
  non-breaking without checking the policy's tolerance rule.
- Deleting old-version code the same day as switch-off. Keep rollback a flag flip.
- Letting exceptions drift. Every exception needs an end date and an owner.
- Announcing dates before the user has checked contractual notice periods.
