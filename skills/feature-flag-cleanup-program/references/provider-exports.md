# Getting a provider export the scorer can read

Read in Phase 1. The scorer wants one record per flag with these fields (missing fields
simply contribute nothing to the score):

| Field | Meaning |
|---|---|
| `key` | flag key exactly as used in code |
| `created` | creation date (ISO 8601 or epoch ms/s) |
| `last_modified` | last change to targeting or config |
| `last_evaluated` | last time any SDK asked for it in the chosen environment (empty = never) |
| `type` | `release`, `experiment`, `temporary`, or a long-lived kind (`kill-switch`, `operational`, `permission`, `permanent`) |
| `archived` | true/false |
| `owner` | team or person |
| `served` | the single variation everyone gets in production, empty if mixed |
| `rollout` | percent of traffic on the new variation (0 or 100 means fully rolled) |

Field names and endpoints below were correct for the providers' documented REST APIs at the
time of writing; APIs evolve, so check the provider's current API reference, and prefer the
provider's built-in CSV export when it has one. Use a read-only token from an environment
variable; never write it into files or shell history that get committed.

## LaunchDarkly

```bash
export LD_PROJECT=default LD_ENV=production   # token in LD_API_TOKEN, set by the user
curl -sf -H "Authorization: $LD_API_TOKEN" \
  "https://app.launchdarkly.com/api/v2/flags/$LD_PROJECT?env=$LD_ENV&summary=0&limit=100" > ld-flags.json
curl -sf -H "Authorization: $LD_API_TOKEN" \
  "https://app.launchdarkly.com/api/v2/flag-statuses/$LD_PROJECT/$LD_ENV" > ld-status.json
```

Follow `_links.next.href` in the response for more pages. Flag status items carry a status name
(for example `new`, `active`, `inactive`, `launched`) and a `lastRequested` timestamp.

Normalize with `jq` (served variation: off variation when the flag is off; fallthrough variation
when it is on with no rules or targets; otherwise mixed):

```bash
jq -n --slurpfile f ld-flags.json --slurpfile s ld-status.json --arg env "$LD_ENV" '
  ($s[0].items | map({key: (._links.parent.href | split("/") | last), last: .lastRequested}) | INDEX(.key)) as $st
  | $f[0].items | map(
      (.environments[$env]) as $e
      | {
          key, created: .creationDate, archived: .archived,
          type: (if .temporary then "release" else "permanent" end),
          owner: (._maintainer.email // ""),
          last_modified: ($e._lastModified // ""),
          last_evaluated: ($st[.key].last // ""),
          served: (
            if ($e.on | not) then (.variations[$e.offVariation].value | tostring)
            elif (($e.rules | length) == 0 and ($e.targets | length) == 0 and ($e.fallthrough.variation != null))
              then (.variations[$e.fallthrough.variation].value | tostring)
            else "" end)
        })' > flags-prod.json
```

If the status item shape differs in your account, inspect one item with
`jq '.items[0]' ld-status.json` and adjust the key extraction. LaunchDarkly also offers
`ld-find-code-refs` (CLI and CI integrations) which uploads code references to the flag's page;
if the user already runs it, its data is a good cross-check for the scan.

## Unleash

```bash
curl -sf -H "Authorization: $UNLEASH_ADMIN_TOKEN" \
  "$UNLEASH_URL/api/admin/projects/default/features" > unleash.json
jq '.features | map({key: .name, created: .createdAt, last_evaluated: (.lastSeenAt // ""),
                     type: .type, archived: false, owner: (.createdBy // ""),
                     stale: .stale})' unleash.json > flags-prod.json
```

Unleash flag types (`release`, `experiment`, `operational`, `kill-switch`, `permission`) map
directly. Unleash also marks flags stale or potentially stale based on the type's expected
lifetime; include that in the review. Per-environment `lastSeenAt` exists in newer versions; use
the production environment's value when available. Served variation requires reading strategies;
for a release flag with a single default strategy at 100% in production, set `served` to `true`.

## GrowthBook

```bash
curl -sf -H "Authorization: Bearer $GROWTHBOOK_SECRET" "$GROWTHBOOK_API/api/v1/features?limit=100" > gb.json
jq '.features | map({key: .id, created: .dateCreated, last_modified: .dateUpdated,
                     owner: .owner, archived: .archived})' gb.json > flags-prod.json
```

Evaluation data is not part of the feature API; if the user tracks feature usage in their
analytics, export it separately and add `last_evaluated`.

## PostHog

```bash
curl -sf -H "Authorization: Bearer $POSTHOG_PERSONAL_API_KEY" \
  "$POSTHOG_HOST/api/projects/$POSTHOG_PROJECT_ID/feature_flags/?limit=200" > ph.json
jq '.results | map({key, created: .created_at, archived: (.deleted // false),
                    rollout: (if (.filters.groups | length) == 1 then (.filters.groups[0].rollout_percentage // 100) else "" end),
                    owner: (.created_by.email // "")})' ph.json > flags-prod.json
```

A flag with `active: false` serves `false` to everyone; set `served` accordingly.

## Statsig, Split, Flagsmith, others

Use the console's export (CSV) or Console/Admin API and map columns with `--map`:

```bash
python3 scripts/flag_inventory.py score --refs flag-refs.json --provider export.csv \
  --map "Name=key" --map "Created At=created" --map "Last Modified=last_modified" --map "Owner=owner" \
  --out flag-inventory.csv
```

If the export has no evaluation data, the score relies on age, served variation and code usage;
say so in the report.

## In-house flags (database table or config file)

```sql
SELECT name AS key, created_at AS created, updated_at AS last_modified,
       CASE WHEN enabled AND rollout_percent = 100 THEN 'true'
            WHEN NOT enabled THEN 'false' ELSE '' END AS served,
       owner, type
FROM feature_flags;
```

Export as CSV (`\copy (...) TO 'flags.csv' CSV HEADER` in psql). If there is no evaluation
tracking, consider adding a counter or a last-evaluated timestamp in the flag client as part of
the guardrail work; it makes the next cleanup much easier.
