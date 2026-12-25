# API version retirement report: <API name> <old version> -> <new version>

Status: <in progress, phase N | complete>  
Prepared: <YYYY-MM-DD>  
Data window: <first log date> to <last log date> (<N> days)

## 1. Policy

- Scheme: <path / header / media type>; default when unspecified: <...>
- Support window after successor GA: <N months>
- Minimum notice before switch-off: <N days>
- Policy document: <path or URL>, approved by <name> on <date>

## 2. Timeline

| Milestone | Planned date | Actual date | Evidence |
|---|---|---|---|
| Successor GA + migration guide | | | <guide URL> |
| Deprecation headers live | | | <deploy id / commit> |
| Announcement sent | | | <sent by, date> |
| Brownout 1 | | | <flag change log> |
| Brownout 2 | | | |
| Brownout 3 | | | |
| Switch-off (410) | | | |
| Old code removed | | | <commit> |

## 3. Header verification

```
<paste: curl -sI <url>/v1/... | grep -iE '^(deprecation|sunset|link):'>
```

Tests enforcing headers: <file:line test names>  
OpenAPI operations marked `deprecated: true`: <count> (<spec path>)

## 4. Traffic: baseline vs latest

Source: `scripts/consumer_traffic.py` outputs in `out/`.

| Metric | Baseline (<date>) | Latest (<date>) | Change |
|---|---:|---:|---:|
| Old-version requests / day (avg) | | | |
| Old-version share of total traffic | | | |
| Distinct consumers on old version | | | |
| Consumers covering 80% of old traffic | | | |
| Unidentified (anonymous) old-version requests / day | | | |

Baseline CSV: `out/<file>`  Latest CSV: `out/<file>`

## 5. Top consumers

| Consumer | Owner contacted | Baseline req/day | Latest req/day | On new version? | Status |
|---|---|---:|---:|---|---|
| | | | | | migrated / in progress / exception / unresponsive |

## 6. Brownouts

| # | Window (UTC) | Length | 410s served | Distinct consumers hit | New consumers discovered | Stopped by flag? | Notes |
|---|---|---|---:|---:|---:|---|---|

## 7. Exceptions

| Consumer | Owner | Reason | Exception ends | Approved by |
|---|---|---|---|---|

## 8. Switch-off decision

- Agreed threshold: <e.g. old version < 0.5% of total requests and no top-20 consumer for 7 consecutive days>
- Measured: <value per day for the last 7 days>
- Decision: <go / no-go>, confirmed by <name> on <date>
- Rollback: flag `<name>`; 410 handler retained until <date>

## 9. Open items and next actions

| Action | Owner | Due |
|---|---|---|
