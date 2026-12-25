---
name: analytics-tracking-plan
description: Designs and maintains product analytics tracking plans - an event taxonomy in object_action form, typed properties, user and group traits, triggers defined at the source of truth, owners and versioning - and audits instrumented code against the plan with a bundled linter that catches naming drift, duplicates, untyped or PII-looking properties and events tracked in code but missing from the plan. Works for Segment, PostHog, Amplitude, Mixpanel and GA4. Use when asked to create a tracking plan, define analytics events for a feature, clean up messy event names, or check that instrumentation matches the spec.
license: MIT
---

# Analytics tracking plan

A tracking plan is done well when every event answers a named question, names follow
one convention without exceptions, each event fires exactly once at a defined trigger
from the most reliable source, properties are typed with allowed values, personal data
is deliberate rather than accidental, and the code matches the plan.

## Start from questions, not events

List the questions the plan must answer, then derive events. An event nobody will query
is cost and noise.

```markdown
| Question | Metric | Events needed |
|---|---|---|
| Where do new workspaces drop off before activation? | 7-day activation funnel | workspace_created, member_invited, invite_accepted, document_edited |
| Which templates lead to retained teams? | Week-4 retention by template | project_created (template), document_edited |
```

Metric definitions come from `$product-metrics`; this skill turns them into events.

## Naming convention

Default: `object_action`, snake_case, past tense, object first so related events sort
together.

| Good | Bad | Why bad |
|---|---|---|
| `project_created` | `createProject`, `Create Project Clicked` | Mixed case, UI-centric |
| `invite_sent` | `send_invite`, `invite` | Not past tense / no action |
| `subscription_upgraded` with `from_plan`, `to_plan` | `upgraded_to_pro`, `upgraded_to_team` | Values encoded in names |
| `report_exported` with `format` | `csv_export_clicked`, `pdf_export_clicked` | One event per variant |

If the workspace already uses "Object Actioned" title case (common in Segment setups),
keep it; consistency beats preference. Never mix styles.

Rules:

- Track outcomes, not clicks. `invite_sent` fires when the invite exists, not when a
  button is pressed. Click tracking is a separate, optional layer.
- Put variants in properties (`format: "csv"`), never in names.
- Limit the vocabulary of actions: created, updated, deleted, viewed, sent, accepted,
  started, completed, failed, upgraded, downgraded, canceled. Add new verbs deliberately.

## Event spec

```json
{
  "name": "invite_sent",
  "description": "A workspace member sent an invitation to an email address",
  "trigger": "Server, after the invitation row is committed in InvitationService.create",
  "source": "server",
  "owner": "growth",
  "version": 2,
  "properties": {
    "workspace_id": { "type": "string", "required": true },
    "inviter_role": { "type": "string", "required": true, "enum": ["owner", "admin", "member"] },
    "invite_method": { "type": "string", "required": true, "enum": ["email", "link", "slack"] },
    "invitee_count": { "type": "integer", "required": true }
  }
}
```

### Client or server?

| Fire from | When |
|---|---|
| Server | Anything about state changes, money, permissions; it cannot be blocked by ad blockers and fires once |
| Client | Pure UI behaviour (viewed, opened, scrolled) and anything with no server round trip |
| Both, deliberately | Rarely; give them different names (`checkout_viewed` client, `order_completed` server) |

Browser events are routinely lost to ad blockers, privacy settings and page unloads, so
server counts run higher; never mix sources within one funnel step.

## Identity and groups

- Call identify once at signup and login with a stable internal user ID, never an
  email as the ID.
- For B2B, attach the account/workspace as a group (Segment `group`, PostHog groups,
  Amplitude groups) so metrics can be computed per account.
- Traits (plan, role, company_size) live on the user or group, not repeated on every
  event, unless the value at event time matters (then add it as an event property).

## Personal data

- Do not send emails, names, phone numbers, free text or IP addresses as event
  properties unless there is a documented purpose and consent basis.
- Use IDs; join to personal data in the warehouse under access control.
- Respect consent state: no non-essential tracking before consent where the law or the
  company's policy requires it.
- Deleting user data in an analytics tool is irreversible; get explicit confirmation
  before running any deletion or suppression request.

## Workflow

```
- [ ] 1. Read AGENTS.md and find the analytics wrapper in the code (rg "track\(|capture\(")
- [ ] 2. Export or reconstruct the current plan; list existing events
- [ ] 3. Write questions and the metrics they need
- [ ] 4. Specify new events and properties; reuse existing ones where possible
- [ ] 5. Lint the plan (script below); fix errors
- [ ] 6. Instrument through the shared wrapper, typed if the codebase is TypeScript
- [ ] 7. Lint again with --scan to diff code against plan
- [ ] 8. Verify events in a debug view or local logs before merging
```

## Lint script

`scripts/lint_tracking_plan.py` validates a JSON plan (format shown in the spec above,
wrapped in `{"events": [...]}`) and can scan code for `track(`, `capture(`, `logEvent(`
and `gtag('event', ...)` calls:

```bash
python3 scripts/lint_tracking_plan.py tracking-plan.json
python3 scripts/lint_tracking_plan.py tracking-plan.json --scan src/ --style snake
```

It errors on missing description, trigger or owner, naming violations, normalized
duplicates (`project_created` vs `Project Created`), non-snake_case or untyped
properties, and events in code that the plan lacks. It warns on non-past-tense actions,
PII-looking property names and planned events not found in code (they may be server-side
in another repo). Calls built from variables cannot be detected; check those by hand.

## Typed wrapper (TypeScript)

Route all tracking through one module so names and properties are checked at compile
time:

```ts
type Events = {
  invite_sent: { workspace_id: string; inviter_role: 'owner' | 'admin' | 'member';
                 invite_method: 'email' | 'link' | 'slack'; invitee_count: number };
  project_created: { project_id: string; template?: 'blank' | 'kanban' };
};

export function track<E extends keyof Events>(event: E, props: Events[E]): void {
  analytics.track(event, props); // Segment; swap for posthog.capture, amplitude.track, etc.
}
```

## Tool notes

- **GA4:** event and parameter names have length and count limits and reserved
  prefixes; check the current GA4 collection limits before finalizing names. Custom
  parameters need registering as custom dimensions to appear in reports.
- **Segment:** Protocols can enforce a tracking plan at ingestion if the workspace has it.
- **PostHog / Amplitude / Mixpanel:** each supports marking events as verified or
  hiding unplanned ones; use that to keep the UI in sync with the plan.

## Gotchas

- Renaming an event breaks every chart and funnel using it. Add the new name, run both
  for a transition period or map in the tool, then retire the old one with a version note.
- Events fired in React effects can double-fire under StrictMode in development and on
  re-renders; fire on the user action or the server outcome.
- Free-text properties explode cardinality and leak personal data.
- Do not send the same event from client and server under one name.

## Verification

Run the linter with `--scan` and get zero errors; trigger each new event once in a local
or staging build and confirm it arrives exactly once with the planned property types
(tool debug view, network tab, or server logs); and confirm each plan question can now
be answered by a query over the specified events.
