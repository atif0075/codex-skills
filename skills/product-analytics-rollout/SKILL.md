---
name: product-analytics-rollout
description: Designs and ships a product analytics tracking plan end to end - starts from the questions the team must answer, audits existing tracking, defines an event taxonomy with naming rules and a typed properties dictionary in a machine-readable plan, generates a typed TypeScript tracker with pluggable vendor transports (Segment, PostHog, Amplitude, Mixpanel, GA4, server SDKs), migrates call sites, validates captured staging events against the plan with a QA script that gates CI, and sets up governance (owners, review, versioning, deprecation). Use when someone says "set up product analytics", "our event names are a mess", "we need a tracking plan", "add typed analytics", "events are missing or duplicated", "validate our tracking before launch", or is switching analytics vendors.
license: MIT
---

# Analytics Tracking Plan

Done well means: a versioned `tracking-plan.json` in the repo where every event exists
to answer a named question and has an owner, a precise trigger and a source (client or
server); a generated, typed tracker that makes undefined events, missing required
properties and invalid enum values compile errors; every call site in the agreed scope
uses it; a QA capture of the key flows in staging validates with zero failures and full
coverage of active events; CI fails on plan lint errors, breaking plan changes without a
version bump, and validation failures; and a short governance doc says how events are
added, reviewed, deprecated and removed. The report shows the before state (audit) and
the after state (lint, validation and coverage output).

## Before you start

| Input | Why | If missing |
|---|---|---|
| The 5-15 product questions analytics must answer this year | Events derive from questions | Run a 20-minute question workshop with the user (Phase 1) |
| Current analytics vendor(s) and SDK versions | Transports and migration | Read `package.json`, server dependency files |
| Repo access (web, mobile, backend) | Audit and implementation | Plan-only engagement; say so in the report |
| A staging environment with analytics pointed at a non-production project/source | QA without polluting prod data | Create a dev project/source in the vendor first |
| Privacy constraints (consent, regions, DPA, data minimisation rules) | PII rules | Ask the privacy owner; default to no raw PII in events |
| Downstream users (dashboards, warehouse models, experiments) | Avoid breaking them | List saved reports that depend on current event names |

Hard stops (confirm first):

- Renaming or removing events that live dashboards, warehouse models, or experiments
  read. Plan a dual-write or alias period instead (Phase 5).
- Sending any new personal data (emails, names, IPs, free text) to a vendor. Requires
  the privacy owner's sign-off; default is hashed or omitted.
- Pointing staging or QA traffic at the production analytics project.
- Changing consent banners or consent-mode behaviour. Coordinate with the privacy owner.

## Phase 1 - Questions and current state

```
- [ ] 1.1 Write the question list with the decision each one informs
- [ ] 1.2 Inventory tracking calls in code
- [ ] 1.3 Inventory events actually arriving in the vendor (last 30 days)
- [ ] 1.4 List downstream dependencies on event names
- [ ] 1.5 Record the audit baseline numbers
```

Question list format (keep it in `analytics/questions.md`):

| # | Question | Decision it informs | Metric | Grain |
|---|---|---|---|---|
| Q1 | Where do new workspaces drop off before activation? | Onboarding priorities | 7-day activation funnel | workspace |
| Q2 | Which plans and features drive upgrades? | Packaging | Upgrade rate by feature use | workspace |

Code inventory:

```bash
rg -n --no-heading -o \
  "(analytics\.track|posthog\.capture|amplitude\.track|mixpanel\.track|gtag\(\s*'event'|track\()\s*\(?\s*['\"][^'\"]+['\"]" \
  --glob '!node_modules' --glob '!dist' --glob '!*.min.js' . | sort > analytics/audit-calls.txt
cut -d: -f3- analytics/audit-calls.txt | grep -oE "['\"][^'\"]+['\"]" | sort | uniq -c | sort -rn > analytics/audit-names.txt
wc -l analytics/audit-calls.txt analytics/audit-names.txt
```

Also search for dynamic event names (template strings, variables) - they hide from the
grep and from any plan:

```bash
rg -n '(track|capture)\(\s*`|(track|capture)\(\s*[a-zA-Z_.]+\s*[,)]' --glob '!node_modules' .
```

Vendor inventory: export the event list with 30-day volumes from the tool (PostHog
event definitions, Amplitude/Mixpanel Lexicon, GA4 Events report, Segment source
schema) or query the warehouse:

```sql
SELECT event, COUNT(*) AS n, COUNT(DISTINCT user_id) AS users, MAX(timestamp) AS last_seen
FROM analytics.events WHERE timestamp > CURRENT_DATE - 30
GROUP BY 1 ORDER BY n DESC;
```

Record the baseline: distinct event names in code, in the vendor, naming styles mixed,
events with no code reference (zombies), code events with no data (dead or broken),
near-duplicates (`Signup Completed`, `signup_completed`, `user_signed_up`).

Exit gate: questions approved by the user; audit numbers written down.

## Phase 2 - Design the taxonomy and plan

Read `references/taxonomy-and-governance.md` before naming anything. Core rules:

- Events are `object_action`, snake_case, past tense: `project_created`,
  `invite_sent`, `report_exported`. Variants go in properties, never in names.
- Each event: description, owner, source (`client`/`server`/`both`), trigger written
  at the source of truth ("after the row commits", "on the billing webhook"), the
  question it serves, properties with required flags, status, version added.
- Properties live in one dictionary with type, enum where values are known,
  description, `global` for super properties, `pii` and `pii_handling` where relevant.
- Prefer server-side events for anything that must be exact (signups, payments, plan
  changes); client events for UI behaviour.
- Identity: define when `identify` and group/workspace calls happen and which id is
  used (internal user id, never email).

Start from `templates/tracking-plan.example.json`, write `analytics/tracking-plan.json`,
and lint until clean:

```bash
python3 scripts/tracking_plan.py lint --plan analytics/tracking-plan.json
```

Map every event to at least one question; delete events that answer none. Map every
legacy event to `keep` / `rename -> new_name` / `drop` in `analytics/migration-map.csv`.

Exit gate: lint passes with zero errors; user (and data consumers) approved the plan
and the migration map.

## Phase 3 - Generate the typed tracker

```bash
python3 scripts/tracking_plan.py gen-ts --plan analytics/tracking-plan.json \
  --out src/analytics/events.gen.ts
```

The generated file exports `EventProps`, `EVENT_NAMES`, `PLAN_VERSION`,
`createTracker(transports, options)` and `memoryTransport()`. Calls are fully typed:

```ts
// src/analytics/index.ts
import { createTracker, memoryTransport, type Transport } from './events.gen';
import { posthogTransport } from './transports/posthog';

const transports: Transport[] = [posthogTransport()];
if (import.meta.env.MODE !== 'production') transports.push(memoryTransport());

export const analytics = createTracker(transports, {
  context: () => ({ app_version: __APP_VERSION__, platform: 'web' }),
  onError: (err, event) => console.warn('analytics transport failed', event, err),
});

// usage - compile error if template is not 'blank' | 'kanban' | 'roadmap'
analytics.track('project_created', { project_id: p.id, template: p.template });
```

Write one transport per vendor from `references/vendor-adapters.md` (Segment, PostHog,
Amplitude, Mixpanel, GA4, and server-side SDKs). Transports must never throw into
product code; the tracker already catches, and transports should also respect consent
state.

Add the generator to the build so the file cannot drift:

```json
{ "scripts": {
    "analytics:gen": "python3 scripts/tracking_plan.py gen-ts --plan analytics/tracking-plan.json --out src/analytics/events.gen.ts",
    "analytics:check": "npm run analytics:gen && git diff --exit-code src/analytics/events.gen.ts"
} }
```

For server code in other languages, generate constants by hand from the plan or extend
the script; keep the plan the single source of truth.

Exit gate: the project type-checks with the generated file (`npx tsc --noEmit` or the
project's equivalent).

## Phase 4 - Implement call sites in safe increments

Work flow by flow, in the order of the question list (activation funnel first):

1. Replace raw vendor calls in one flow with `analytics.track(...)`.
2. Move triggers to the source of truth: server-side for state changes, client only
   for UI-only behaviour. Remove click-time "success" events that fire before success.
3. Add a unit or component test per event asserting it fires once with the right
   properties, using `memoryTransport`:

```ts
import { createTracker, memoryTransport } from '../analytics/events.gen';
test('project_created fires once after save', async () => {
  const log: any[] = [];
  const analytics = createTracker([memoryTransport(log)]);
  await createProject({ analytics, template: 'kanban' });
  expect(log.filter(e => e.event === 'project_created')).toHaveLength(1);
  expect(log[0].properties).toMatchObject({ template: 'kanban' });
});
```

4. Commit per flow so each step can be reviewed and reverted alone.

After each flow, the grep from Phase 1 should show fewer raw vendor calls. Track the
count in the report.

## Phase 5 - Migration without breaking downstream

For each `rename` in the migration map:

- **Dual-write period**: send both old and new names for at least one full reporting
  cycle (e.g. 30 days), or use the vendor's transformation/aliasing feature where it
  exists, so dashboards can switch.
- Update dashboards, saved insights, warehouse models and experiment metrics to the new
  names; list each one in the report.
- Then remove the old name and mark it `deprecated` -> removed in the plan with a
  version bump.

For `drop` events, confirm no downstream consumer first. Historical data stays in the
vendor; note the cut-over date in the plan so analysts know where series change.

## Phase 6 - QA in staging

Capture events while running the key flows in staging, then validate against the plan.

Capture options (pick what fits):

- **Playwright run** of the key flows with `memoryTransport` enabled in staging builds:
  read `window.__trackLog` at the end of each test and append to `qa-capture.jsonl`.

```ts
// e2e/analytics.capture.spec.ts
import { test } from '@playwright/test';
import fs from 'node:fs';
test.afterEach(async ({ page }) => {
  const log = await page.evaluate(() => (globalThis as any).__trackLog ?? []);
  fs.appendFileSync('qa-capture.jsonl', log.map((e: unknown) => JSON.stringify(e)).join('\n') + '\n');
});
```

- **Vendor export** from the staging project (PostHog, Amplitude, Mixpanel raw export,
  Segment source debugger or a webhook destination) converted to JSONL with
  `event` and `properties` keys.
- **Server events**: a logging transport writing JSONL in the staging environment.

Validate:

```bash
python3 scripts/tracking_plan.py validate --plan analytics/tracking-plan.json \
  --events qa-capture.jsonl --ignore-prefix '$' --require-coverage
```

It reports unknown events, missing required properties, bad types and enum values,
unexpected properties, email-like values in non-PII properties, deprecated events still
firing, likely double fires, and plan events never observed. Fix and re-run until it
passes. Save the passing output for the report.

Exit gate: validation PASS with coverage of all active events in scope.

## Phase 7 - Governance and CI

Add to CI (any CI system; GitHub Actions example - the checkout step needs
`fetch-depth: 0` so `origin/main` is available):

```yaml
- name: Tracking plan lint
  run: python3 scripts/tracking_plan.py lint --plan analytics/tracking-plan.json
- name: Breaking-change check
  run: |
    git show origin/main:analytics/tracking-plan.json > /tmp/plan-main.json || exit 0
    python3 scripts/tracking_plan.py diff --old /tmp/plan-main.json --new analytics/tracking-plan.json
- name: Generated tracker up to date
  run: npm run analytics:check
```

Make the `diff` step a required check that a reviewer reads; use `--fail-on-breaking`
if the team wants breaking changes blocked unless the version's major part changed.
Add CODEOWNERS for `analytics/tracking-plan.json` (`$codeowners-setup`).

Write `analytics/GOVERNANCE.md` from the reference: how to propose an event (PR to the
plan with question and trigger), who reviews, naming rules, PII rules, deprecation
policy, versioning, and the monthly hygiene check (zombie and dead events).

## Phase 8 - Proof and report

Fill `templates/report.md`: question list, audit baseline vs final (event names,
naming styles, raw vendor calls remaining, duplicates), plan summary, files changed,
tests added, migration status per renamed event and downstream asset, the passing
validation output, CI checks added, and open items. Cite command output for each number.

## Pitfalls

- **Tracking clicks instead of outcomes.** `save_clicked` fires on failures; track
  `project_created` where the save commits.
- **Event names with variants** (`export_csv_clicked`, `export_pdf_clicked`).
- **Renaming in place** and breaking every dashboard overnight.
- **PII by accident**: free-text properties, URLs with emails in query strings, form
  values. Lint names, validate values, and strip query strings.
- **Client-only revenue events**: ad blockers and refreshes make them wrong. Use server
  or webhook sources for money.
- **A plan document nobody enforces.** Without generated types and CI checks it drifts
  within weeks.
- **QA against production projects**: test events pollute real data permanently.
- **Too many events.** Each must answer a question; fewer, well-defined events beat a
  long list of half-used ones.
