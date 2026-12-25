# Brownouts, migration guide and consumer communications

## 1. Brownout mechanics

### Flag-gated handler (Express)

```js
import { flags } from '../flags.js';          // your flag client
const GUIDE = 'https://developer.example.com/migrate/v1-to-v2';

export async function v1Brownout(req, res, next) {
  const consumer = req.auth?.consumerId ?? 'anonymous';
  const on = await flags.isEnabled('api-v1-brownout', { consumer });
  const exempt = await flags.isEnabled('api-v1-brownout-exempt', { consumer });
  if (!on || exempt) return next();
  req.log.warn({ consumer, path: req.path, brownout: true }, 'v1 brownout response');
  res.status(410).type('application/problem+json').json({
    type: 'https://developer.example.com/problems/version-retired',
    title: 'API version v1 is retired',
    status: 410,
    detail: 'Scheduled brownout of API v1. See the migration guide.',
    instance: req.originalUrl,
  });
}
// order: app.use('/v1', deprecateV1, v1Brownout, v1Router)
```

### Time-boxed without a flag service

If there is no flag service, read the window from config that is reloaded at runtime
(environment variable re-read per request is not enough if the process caches env).
A config-map or parameter-store value with a short cache works:

```python
from datetime import datetime, timezone

def brownout_active(cfg) -> bool:
    # cfg["windows"] = [["2026-11-12T14:00:00Z", "2026-11-12T14:30:00Z"], ...]
    now = datetime.now(timezone.utc)
    for start, end in cfg.get("windows", []):
        if datetime.fromisoformat(start.replace("Z", "+00:00")) <= now < datetime.fromisoformat(end.replace("Z", "+00:00")):
            return True
    return False
```

Still keep a kill switch (`cfg["force_off"]`) that overrides the schedule.

### Partial brownouts

For very high-traffic APIs, a brownout can reject a percentage of requests rather than all
of them: hash the consumer id into 100 buckets and reject buckets below N. This keeps each
consumer's experience consistent (all or nothing) within the window. Do not reject a
random percentage per request; that looks like flakiness and gets retried away.

### Escalation schedule (example, scale to your notice period)

| # | Window length | Time of day | Scope |
|---|---|---|---|
| 1 | 15 min | Lowest-traffic hour | All non-exempt consumers |
| 2 | 1 hour | Low-traffic hour | All non-exempt consumers |
| 3 | 4 hours | Business hours in main consumer time zone | All non-exempt consumers |
| 4 (optional) | 24 hours | Full day | All non-exempt consumers |

### During each window

- Watch: brownout responses per minute, distinct consumers hit, new-version error rate (a
  surge of migrations can expose new-version bugs), support ticket volume.
- Stop early if: the new version's error rate rises, or a consumer with an exception was
  hit (flag misconfiguration).
- Record start, end, responses served, distinct consumers, new consumer ids.

Example log query for the brownout log (Logs Insights style):

```
fields @timestamp, consumer, path
| filter brownout = 1
| stats count(*) as hits, min(@timestamp) as first, max(@timestamp) as last by consumer
| sort hits desc
```

## 2. Migration guide outline

Publish at a stable URL that goes in the `Link` header. Sections:

1. **Summary.** What is retired, the dates (deprecation, each brownout, sunset), who is
   affected, and the one-line action.
2. **Am I affected?** How a consumer checks: the response headers, the dashboard if you
   expose usage, or "contact us with your key id".
3. **Field and endpoint mapping table.**

   | v1 | v2 | Notes |
   |---|---|---|
   | `GET /v1/orders?page=2` | `GET /v2/orders?cursor=...` | Offset pagination replaced by cursor |
   | `order.total` (string, dollars) | `order.total_amount` (integer, minor units) + `currency` | Divide by 100 for USD |
   | `status: "cancelled"` | `status: "canceled"` | Spelling normalised |

4. **Before and after examples** for every changed endpoint: full request and response
   in both versions, copy-pasteable.
5. **SDK upgrade notes** with exact package versions.
6. **Testing your migration**: a sandbox base URL, or the `Api-Version` header to try the
   new behaviour before switching.
7. **Timeline** with dates and what happens on each.
8. **Getting help**: support channel, office hours if offered.

Generate the mapping table from the spec diff (`oasdiff changelog`) and then edit it by
hand. The diff tool lists changes; it cannot explain semantic ones like units.

## 3. Communications drafts

These are drafts for a human to review and send. Never send them from the agent.

### Announcement (T0)

```
Subject: Action needed by <SUNSET DATE>: API v1 is being retired

Hi <name>,

Your account (<consumer id>) made <N> requests to API v1 in the last 30 days, most
recently on <last_seen>. API v1 will be switched off on <SUNSET DATE>.

What changes: <one or two sentences>.
What to do: follow the migration guide at <URL>. Most integrations need changes to
<top endpoints for this consumer>.

Scheduled brownouts, during which v1 will return 410 errors:
- <date, time, duration>
- <date, time, duration>

Reply to this email if you need help or cannot meet the date.
```

Personalise `<N>`, `<last_seen>` and top endpoints from `out/v1-consumers.csv`. A message
that names the consumer's own endpoints gets acted on; a generic notice gets filtered.

### Brownout reminder (one week before each window)

```
Subject: Reminder: API v1 brownout on <date> <time UTC> (<duration>)
```

Body: the window, what callers will see (410 with a problem body), the guide link, and
the consumer's latest request count so they can see whether they are still affected.

### Final notice (one to two weeks before sunset)

Only to consumers still present in the latest weekly CSV. Include their last 7 days of
request counts.

### Changelog entry

```markdown
## 2026-11-01

### Deprecated
- API v1 is deprecated and will be switched off on 2026-12-31. All v1 responses now carry
  `Deprecation`, `Sunset` and `Link` headers. Migration guide: <URL>.
- Brownouts: 2026-11-12 14:00 UTC (15 min), 2026-11-26 14:00 UTC (1 h), 2026-12-10 15:00 UTC (4 h).
```

## 4. Exceptions

An exception lets a named consumer keep using the old version past a brownout or sunset.
Record in a table the agent keeps in the report:

| Consumer | Owner | Reason | Exempt from | Exception ends | Approved by |
|---|---|---|---|---|---|

An exception without an end date is a permanent fork of the API. Refuse to record one;
ask the user for a date.
