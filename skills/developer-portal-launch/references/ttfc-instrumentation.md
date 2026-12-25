# Instrumenting time to first call

Read in Phase 2, and again in Phase 8 before the post-launch measurement.

## Definitions

| Metric | From | To | Why |
|---|---|---|---|
| TTFC | Account signup | First 2xx response to an authenticated request with that account's credentials | The developer's real experience |
| Signup to key | Signup | First key or OAuth client issued | Friction in onboarding UI or approvals |
| Key to first success | First key | First 2xx | Friction in docs, auth, SDKs |
| Activation rate | Signups | Accounts with a first success within the window | Share who get anywhere |

Window: count a conversion only if it happens within N days of signup (default 7). Without a
window, old accounts that come back months later distort medians.

Report medians and P75/P90, never only the mean: TTFC distributions are long-tailed.

## Events to emit

| Event | Emitted by | Fields |
|---|---|---|
| `signup` | Portal backend on account creation (after email verification if required) | account_id, timestamp, source (organic, invite, sales) |
| `key_created` | Key service | account_id, timestamp, environment (sandbox/live), key prefix (never the key) |
| `request` | Gateway or API middleware, sampled or first-N per account | account_id, timestamp, environment, status, operationId |
| `first_success` | Optional: computed server-side when an account's first 2xx happens | account_id, timestamp, environment |

Emitting `first_success` server-side (a flag on the account set once) is cheap and avoids
shipping every request event to analytics.

Never include API keys, tokens, request bodies or personal data beyond the account id in
these events.

## Backfilling from existing data

From a relational store with accounts and keys, and gateway logs in a warehouse:

```sql
-- signups and keys (PostgreSQL)
SELECT id AS account_id, 'signup' AS event, created_at AS timestamp, '' AS environment, '' AS status
FROM accounts
UNION ALL
SELECT account_id, 'key_created', MIN(created_at), environment, ''
FROM api_keys GROUP BY account_id, environment;

-- first success per account and environment from request logs
SELECT account_id, 'first_success' AS event, MIN(ts) AS timestamp, environment, '200' AS status
FROM api_request_logs
WHERE status BETWEEN 200 AND 299
GROUP BY account_id, environment;
```

Export with `\copy (...) TO 'events.csv' CSV HEADER` in psql, or the warehouse's export.

From gateway logs without a warehouse (JSON access logs with `account_id`, `status`, `time`):

```bash
jq -c 'select(.account_id != null) | {account_id, event:"request", timestamp:.time, environment:.env, status:(.status|tostring)}' \
  access-*.log > requests.jsonl
```

AWS API Gateway: enable access logging with a format including `$context.identity.apiKeyId`
or your authorizer's account id and `$context.status`, then query in CloudWatch Logs Insights.
Kong, Apigee, Tyk and Cloudflare all expose equivalent per-request logs; map their consumer
id to account_id.

## Running the analysis

```bash
python3 scripts/ttfc.py events.csv --window-days 7 --environment sandbox
python3 scripts/ttfc.py events.csv --window-days 7 --split 2026-11-15 --json out/ttfc.json
```

Interpretation guide:

| Pattern | Likely cause | Where to look |
|---|---|---|
| Low signup -> key conversion | Approval step, confusing dashboard, key not auto-created | Onboarding UI, approval process |
| Many accounts with requests but no 2xx | Auth confusion (header name, bearer vs basic), wrong base URL, test key on live URL | Status code mix for those accounts; error messages |
| Long key -> success median with high conversion | Toolchain setup, SDK install friction | Quickstart steps, SDK install |
| Good medians, poor P90 | A subset hits a specific blocker (region, language, proxy) | Segment by source, SDK, country |

For accounts with requests but no success, list their most common status codes and error
codes; that list is often the best prioritised to-do list for docs and error messages.

## Qualitative baseline when there is no data

Run the walk-through with two or three people who have not used the API, in a clean browser
and shell, with screen recording. Record time per step and every hesitation. Report as
observations ("2 of 3 participants did not find the key page"), not as metrics.

## Ongoing

- Put median TTFC, activation rate, and the "requests but no success" count on the team's
  dashboard, by weekly cohort.
- Re-run the clean walk-through after every significant docs or onboarding change.
