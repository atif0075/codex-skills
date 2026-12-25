# Jira Automation smart values and rule debugging

Read this when a rule uses smart values, web requests, lookups or branches, or when a rule
runs but produces the wrong result.

## Core smart values

| Smart value | Gives |
|---|---|
| `{{issue.key}}`, `{{issue.id}}` | Key (OPS-12) and numeric ID |
| `{{issue.summary}}`, `{{issue.description}}` | Text fields (description renders as wiki-style text) |
| `{{issue.status.name}}`, `{{issue.issueType.name}}` | Names of status and type |
| `{{issue.assignee.accountId}}`, `{{issue.assignee.displayName}}` | Assignee |
| `{{issue.reporter.emailAddress}}` | Only if the actor can see emails |
| `{{issue.fields.customfield_10016}}` or `{{issue.Story Points}}` | Custom fields by ID (stable) or name (breaks on rename) |
| `{{issue.parent.key}}` | Parent (subtask or child of epic) |
| `{{issue.url}}` | Browse link |
| `{{triggerIssue.key}}` | Issue that fired the rule, inside a branch |
| `{{fieldChange.fromString}}`, `{{fieldChange.toString}}` | Old/new value in a Field value changed trigger |
| `{{initiator.accountId}}` | User whose action fired the rule |
| `{{comment.body}}`, `{{comment.author.displayName}}` | In comment triggers |
| `{{webhookData}}` | Parsed JSON body of an incoming webhook |
| `{{webResponse.status}}`, `{{webResponse.body.id}}` | After Send web request with "wait for response" |
| `{{lookupIssues.size}}` | Count after Lookup issues |
| `{{rule.name}}`, `{{rule.actor.displayName}}` | Rule metadata |

## Dates

- `{{now}}`, `{{now.plusDays(7)}}`, `{{now.plusBusinessDays(3)}}`, `{{now.minusHours(2)}}`
- Format: `{{now.format("yyyy-MM-dd")}}`, `{{issue.created.jiraDate}}`, `{{issue.duedate.isoDate}}`
- Compare: `{{issue.duedate.isBefore(now)}}` inside an Advanced compare condition (`equals true`).
- Rules run in the rule's configured time zone; scheduled rules that check "today" drift if the
  team spans zones.

## Lists and iteration

```text
{{#issue.labels}}{{.}}{{^last}}, {{/}}{{/}}                  -> "a, b, c"
{{#lookupIssues}}* {{key}} {{summary}}
{{/}}                                                     -> one line per looked-up issue
{{issue.subtasks.size}}                                   -> count of subtasks
{{issue.fixVersions.name.join(", ")}}                     -> names joined
```

## Text functions

`{{issue.summary.toLowerCase()}}`, `.trim()`, `.substring(0, 50)`, `.replace("x","y")`,
`.match("([A-Z]+-\d+)")`, `.isEmpty()`, `.asNumber`, `.urlEncode`, `.jsonEncode`.

Use `.jsonEncode` on every user-supplied value placed into a JSON web request body; a quote in a
summary otherwise breaks the JSON.

```json
{"text": "{{issue.key}}: {{issue.summary.jsonEncode}}", "url": "{{issue.url}}"}
```

## Math and conditionals

- `{{#=}}{{issue.Story Points}} * 2{{/}}`
- `{{#if(equals(issue.priority.name, "Highest"))}}PAGE{{/}}`
- `{{issue.assignee.displayName|Unassigned}}` gives a default when empty.

## Variables

Create variable action: `{{myVar}}` is always a string. Convert with `.asNumber` before math, and
compare with Advanced compare.

## Debugging a rule

1. Add a "Log action" with the smart values you rely on, run once, read the Audit log.
2. Empty output means the path is wrong or the actor cannot see the field; try the field ID form.
3. In branches, `{{issue}}` is the branch issue; use `{{triggerIssue}}` for the original.
4. Actions inside a branch run in parallel per issue; do not assume order between them.
5. A rule edited by one action and re-triggered by "Issue updated" is a loop; narrow the trigger
   or add a condition on `{{initiator}}`.
6. "Re-fetch issue data" action is needed when a previous action changed a field and a later
   condition reads it.

## Incoming webhook pattern

- Trigger: Incoming webhook, "Issues provided in the webhook HTTP POST body" or a JQL.
- Caller sends the secret header shown on the trigger page; keep it in the caller's secret store.
- Validate input with an Advanced compare on `{{webhookData.type}}` before any create/edit.
- Return value: incoming webhooks respond immediately; callers must not wait on rule results.
