---
name: jira-automation
description: Automates Jira Cloud through the REST API v3 and Jira Automation rules - JQL search with the /search/jql endpoint and nextPageToken paging, creating and editing issues with Atlassian Document Format, transitions, custom field mapping, bulk operations, webhooks and smart-value rules. Use when asked to script Jira tickets, sync issues from another tool, bulk-update or transition issues, build a Jira report from JQL, or design and debug an automation rule.
license: MIT
---

# Jira automation

Done well means: every write is scoped by a JQL query you ran first and showed to the user,
issues are identified by key and users by `accountId`, custom fields are resolved by ID, and
a bulk change is tried on one issue before it touches hundreds.

## Pick the mechanism

| Need | Use | Why |
|---|---|---|
| React to Jira events inside Jira (assign, transition, comment) | Automation rule | No hosting, audit log, runs as a rule actor |
| One-off or scheduled bulk change, report, migration | REST API script | Version control, dry runs, retries |
| Push events to your service | Admin webhook (site) or dynamic webhook (Connect/OAuth app) | Near real time |
| Logic that lives inside Jira UI for many sites | Forge app | Hosted by Atlassian, scoped permissions |
| Jira Data Center / Server | REST API v2 with a personal access token | v3 and ADF are Cloud only |

## Before touching anything

1. Read `AGENTS.md` for where credentials live and which HTTP client the repo uses.
2. Confirm site URL (`https://<site>.atlassian.net`), Cloud vs Data Center, and the project keys.
3. Credentials: for scripts, an API token with the user's email (Basic auth). For apps, OAuth 2.0
   (3LO) against `https://api.atlassian.com/ex/jira/<cloudId>/rest/api/3/...`. Never hard-code
   tokens; read them from env (`JIRA_EMAIL`, `JIRA_API_TOKEN`).
4. Calls need network. In a Codex sandbox with network off, write the script and ask the user
   to run it or approve network access.

```bash
curl -s -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "Accept: application/json" \
  "https://$JIRA_SITE.atlassian.net/rest/api/3/myself" | jq '{accountId, displayName}'
```

## Search: JQL with token paging

The old `/rest/api/3/search` (startAt/total) was removed from Cloud in 2025. Use
`/rest/api/3/search/jql`, which pages with `nextPageToken` and returns only IDs unless you
ask for `fields`.

```python
import os, time, requests

SITE = f"https://{os.environ['JIRA_SITE']}.atlassian.net"
S = requests.Session()
S.auth = (os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"])
S.headers.update({"Accept": "application/json", "Content-Type": "application/json"})

def call(method, path, **kw):
    for attempt in range(6):
        r = S.request(method, SITE + path, timeout=30, **kw)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
            continue
        r.raise_for_status()
        return r.json() if r.content else None
    raise RuntimeError(f"gave up on {method} {path}")

def search(jql, fields=("summary", "status", "assignee")):
    token = None
    while True:
        body = {"jql": jql, "fields": list(fields), "maxResults": 100}
        if token:
            body["nextPageToken"] = token
        page = call("POST", "/rest/api/3/search/jql", json=body)
        yield from page.get("issues", [])
        token = page.get("nextPageToken")
        if not token:
            break
```

- Need a count first? `POST /rest/api/3/search/approximate-count` with `{"jql": ...}`. It is
  approximate; do not use it to verify a bulk change, recount with a real search.
- Always bound JQL: `project = OPS AND updated >= -30d`. An unbounded JQL in a script is a
  full-site scan.
- Prefer POST for search so long JQL is not URL-encoded into a 400.

## Fields: resolve IDs, never guess

```python
fields = call("GET", "/rest/api/3/field")
by_name = {f["name"]: f["id"] for f in fields}      # "Story Points" -> "customfield_10016"
```

Names are not unique (two "Team" fields is common); when duplicates exist, show the user the
candidates with their `schema` and ask. For the fields an issue type requires on create:

```bash
GET /rest/api/3/issue/createmeta/OPS/issuetypes            # list issue types and IDs
GET /rest/api/3/issue/createmeta/OPS/issuetypes/10001      # fields, required flags, allowed values
```

## Create and edit issues

Text fields such as `description` and comment bodies are Atlassian Document Format (ADF) in v3,
not Markdown or plain strings.

```python
def adf(text):
    return {"type": "doc", "version": 1, "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": line}]}
        for line in text.split("\n") if line.strip()
    ]}

issue = call("POST", "/rest/api/3/issue", json={"fields": {
    "project": {"key": "OPS"},
    "issuetype": {"id": "10001"},
    "summary": "Rotate staging TLS certificate",
    "description": adf("Cert expires 2026-11-30.\nOwner: platform team."),
    "labels": ["certs"],
    "assignee": {"accountId": "5b10ac8d82e05b22cc7d4ef5"},
    "customfield_10016": 3,
}})
print(issue["key"])
```

| Operation | Endpoint | Note |
|---|---|---|
| Edit fields | `PUT /rest/api/3/issue/{key}` with `fields` or `update` | `update` supports add/remove on labels, components |
| Add comment | `POST /rest/api/3/issue/{key}/comment` with ADF `body` | |
| Change status | `GET` then `POST /rest/api/3/issue/{key}/transitions` | Status is not a writable field |
| Bulk create | `POST /rest/api/3/issue/bulk` | Up to 50 issues per call; check per-item `errors` |
| Link issues | `POST /rest/api/3/issueLink` | Type names from `/rest/api/3/issueLinkType` |
| Find a user | `GET /rest/api/3/user/search?query=` | Returns `accountId`; emails may be hidden by privacy settings |

Transitions are workflow-specific: fetch available ones per issue and match by target status
name, because the transition ID differs between workflows.

```python
def transition_to(key, status_name):
    ts = call("GET", f"/rest/api/3/issue/{key}/transitions")["transitions"]
    match = [t for t in ts if t["to"]["name"].lower() == status_name.lower()]
    if not match:
        raise ValueError(f"{key}: no transition to {status_name}; available {[t['to']['name'] for t in ts]}")
    call("POST", f"/rest/api/3/issue/{key}/transitions", json={"transition": {"id": match[0]["id"]}})
```

Add `?notifyUsers=false` on edits only when the user asks for silent bulk changes; it needs
admin rights and hides changes people may need to see.

## Bulk change workflow

```
- [ ] 1. Write the JQL; run it read-only and show count + 5 sample keys
- [ ] 2. Print the planned change per issue (dry run, default mode of the script)
- [ ] 3. Get explicit user confirmation for the exact JQL and change
- [ ] 4. Apply to ONE issue, re-read it, check the change and the history
- [ ] 5. Apply to the rest at a steady rate, logging key -> result to a file
- [ ] 6. Re-run the JQL to prove the target state; list failures for retry
```

Deletes (`DELETE /rest/api/3/issue/{key}`) are irreversible. Never delete without the user
confirming the exact list; prefer a "Won't do" transition or a label.

## Automation rules

Structure: trigger -> conditions -> actions, optionally inside branches. Design rules so they
are narrow, observable and cannot loop.

| Goal | Trigger | Condition | Action |
|---|---|---|---|
| Auto-assign bugs by component | Issue created | Issue type = Bug | Assign issue (by component lead or smart value) |
| Close stale waiting tickets | Scheduled, with JQL `status = "Waiting for customer" AND updated <= -14d` | - | Transition to Closed + comment |
| Parent done when all children done | Issue transitioned (to Done) | Branch: parent; JQL condition no open children | Transition parent |
| External system creates/updates issues | Incoming webhook | `{{webhookData}}` checks | Create or edit issue |
| Notify a service | Field value changed | Advanced compare | Send web request |

Smart values worth knowing: `{{issue.key}}`, `{{issue.summary}}`,
`{{issue.fields.customfield_10016}}`, `{{now.plusBusinessDays(3)}}`, `{{webhookData.ticket.id}}`,
`{{#lookupIssues}}{{key}} {{/}}` after a Lookup issues action. For the full catalog and debugging
patterns, read [references/smart-values.md](references/smart-values.md) when writing or fixing a
rule that uses smart values or web requests.

Rule rules:

- Leave "Allow rule trigger" (rules triggering other rules) off unless the chain is designed;
  it is the usual cause of loops and runaway execution counts.
- Scheduled rules: use the JQL option so the rule runs per matching issue and skips when none.
- Rule actor: actions run as "Automation for Jira" by default; permissions of that actor decide
  what the rule can do. If an action silently does nothing, check project permissions first.
- Executions count against plan limits. A rule on "Issue updated" in a busy project burns them;
  prefer "Field value changed" with the specific field.
- Send web request: put secrets in the header, never in the URL; tick "Delay execution of
  subsequent rule actions until we've received a response" only when you use the response.

## Webhooks

Site admin webhooks (Settings -> System -> WebHooks) are configured by an admin with a JQL
filter; they are not signed by default, so either add a secret query token checked server side
or terminate on a URL that is not guessable. OAuth/Connect apps register dynamic webhooks via
`POST /rest/api/3/webhook`; these expire after 30 days and must be refreshed with
`PUT /rest/api/3/webhook/refresh`. Process events idempotently by `issue.id` plus `timestamp`.

## Gotchas

- `assignee: {"name": ...}` fails in Cloud; only `accountId` works.
- Story points live in different custom fields per site (and team-managed vs company-managed).
- Team-managed projects have their own issue types and fields; IDs differ from company-managed.
- `fields=*all` makes searches slow; request only what you print or write.
- A field missing from the edit screen returns "Field cannot be set"; check
  `GET /rest/api/3/issue/{key}/editmeta`.
- Sprint is a custom field holding sprint IDs; moving issues uses the Agile API
  (`POST /rest/agile/1.0/sprint/{id}/issue`).

## Verification

- Re-run the scoping JQL plus the new state (`... AND status = Done`) and compare counts.
- Open two changed issues' history (`GET /rest/api/3/issue/{key}/changelog`) to confirm author and values.
- For rules: Automation -> Audit log shows each execution, matched issues and failed actions.

## Report template

```markdown
**Scope:** JQL `project = OPS AND labels = legacy AND status != Done` (212 issues)
**Change:** transitioned to "Won't do", comment added; notifications on
**Result:** 209 succeeded, 3 failed (OPS-1402, OPS-1517, OPS-1688: transition not available from Blocked)
**Proof:** re-run JQL returns 3; log at out/ops-cleanup-2026-10-28.csv
```
