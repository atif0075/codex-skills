# Taxonomy rules and governance

## Event naming

| Rule | Good | Bad |
|---|---|---|
| `object_action`, snake_case | `project_created` | `createProject`, `Project Created` (unless the whole workspace already uses Title Case - then keep one convention, never mix) |
| Past tense: something happened | `invite_sent` | `send_invite`, `invite` |
| Object first, so related events sort together | `report_exported`, `report_shared` | `exported_report` |
| Variants in properties | `report_exported {format: "csv"}` | `csv_report_exported` |
| Business outcome, not UI widget | `subscription_upgraded` | `upgrade_button_clicked` (fine as a separate UI event only if a question needs it) |
| No vendor-reserved prefixes | `page_viewed` if needed | `$pageview` (PostHog reserved), GA4 reserved names like `session_start` |

Standard verbs keep the set small: created, updated, deleted, viewed, started,
completed, failed, sent, received, invited, accepted, connected, disconnected, exported,
imported, shared, upgraded, downgraded, cancelled, renewed.

## Properties dictionary

- One definition per property name across all events. `plan` means the same thing
  everywhere; if it does not, use different names (`from_plan`, `to_plan`).
- Types: string, number, integer, boolean, datetime (ISO 8601 string), array, object.
  Prefer flat scalars; vendors handle nested objects inconsistently.
- Enums for known value sets. Lowercase snake_case values.
- Ids as strings. Never use emails or names as ids.
- Units in the name when numeric: `duration_ms`, `amount_cents`, `file_size_bytes`.
- Currency amounts as integer minor units plus a `currency` (ISO 4217) property.
- `global: true` for super/context properties added to every event by the tracker
  (`app_version`, `platform`, `workspace_id`).

## Identity and groups

Write these decisions into the plan's header:

- Anonymous id before signup; `identify(internal_user_id)` at signup and login; reset on
  logout on shared devices.
- B2B: a group/workspace call (Segment `group`, PostHog groups, Amplitude groups,
  Mixpanel group analytics) so workspace-level analysis does not need joins. Make
  `workspace_id` a global property as well.
- Server events use the same internal user id as the client identify, or the
  anonymous id passed from the client for pre-signup events.

## Source of truth

| Event type | Source |
|---|---|
| Account created, plan changed, payment succeeded, refund | Server or billing webhook |
| Object created/deleted (projects, documents) | Server after commit |
| UI interactions (opened panel, viewed tab) | Client |
| Page/screen views | Client SDK's page/screen call |
| Emails sent/opened | ESP webhooks into the warehouse, not client code |

## PII rules (defaults; the privacy owner can tighten them)

- No raw email, phone, name, postal address, IP, payment data or free text in event
  properties sent to analytics vendors.
- If a person-level link is needed, use the internal id. If an email must be matched
  across systems, hash it server-side with a secret salt (and record that in
  `pii_handling`).
- Strip query strings and fragments from URLs captured as properties, or allow-list
  parameters (UTM fields).
- Respect consent: transports check consent state before sending; queue or drop events
  until consent is known, as the privacy owner decides.
- Data residency: use the vendor region the privacy owner approved (EU vs US hosts).

This is engineering guidance for data minimisation, not legal advice; the privacy
owner or counsel decides what is lawful for the product.

## Versioning

`version` in the plan follows semver:

- **major**: an event or property removed, a type changed, enum values removed, a
  property made required. Requires a migration note and downstream sign-off.
- **minor**: events, optional properties or enum values added.
- **patch**: descriptions, owners, triggers clarified.

`tracking_plan.py diff` classifies changes and suggests the bump.

## Deprecation policy

1. Mark the event `"status": "deprecated"` with `deprecation_note` (replacement and
   date). The generated types mark it `@deprecated`; validation flags it if still firing.
2. Dual-write the replacement for at least one reporting cycle.
3. Move dashboards and models; list them in the PR.
4. Remove the event from code and the plan (major bump). Record the cut-over date.

## Governance doc outline (`analytics/GOVERNANCE.md`)

1. Purpose: tracking plan is the source of truth; code is generated from it.
2. Adding an event: open a PR changing `tracking-plan.json` with the question, trigger,
   source and owner; run lint; regenerate types; add a test using `memoryTransport`.
3. Review: CODEOWNERS (analytics owner + the event's owner team). Reviewer checks the
   question, naming, trigger precision, PII.
4. Changing or removing: follow the deprecation policy and versioning rules.
5. QA: staging capture + `validate` before release for flows touched.
6. Hygiene, monthly: compare vendor event list with plan; zombie events (in vendor, not
   in plan) and dead events (in plan, no data for 30 days) get an owner decision.
7. Access: who can create events directly in vendor UIs (ideally nobody; block
   unplanned events where the vendor supports it).

## Hygiene query (warehouse)

```sql
-- events seen in the last 30 days that are not in the plan (load plan names into a table first)
SELECT e.event, COUNT(*) n
FROM analytics.events e
LEFT JOIN analytics.plan_events p ON p.name = e.event
WHERE e.timestamp > CURRENT_DATE - 30 AND p.name IS NULL
GROUP BY 1 ORDER BY n DESC;
```
