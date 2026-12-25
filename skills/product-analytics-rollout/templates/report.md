# Analytics Tracking Plan - Report

Product: <name>    Vendor(s): <...>    Plan version: <x.y.z>    Prepared: <date>
Scope: <web / mobile / backend services covered>

## 1. Questions the plan answers

| # | Question | Decision it informs | Events |
|---|---|---|---|
| Q1 | | | |

## 2. Audit: before vs after

| Measure | Before | After | Source |
|---|---|---|---|
| Distinct event names in code | | | audit-names.txt |
| Distinct event names in vendor (30 days) | | | vendor export / SQL |
| Naming styles in use | | 1 | |
| Raw vendor calls outside transports | | | rg count |
| Near-duplicate events | | 0 | lint |
| Zombie events (vendor only) / dead events (code only) | | | |
| Plan lint errors | n/a | 0 | `tracking_plan.py lint` |

## 3. Plan summary

- Events: <n> (client <n>, server <n>). Properties: <n> (global <n>, PII-flagged <n>).
- Identity and group rules: <summary>
- PII decisions (approved by <privacy owner>): <summary>

## 4. Implementation

| Flow | Events | Files changed | Tests added | Commit |
|---|---|---|---|---|
| | | | | |

Generated tracker: `src/analytics/events.gen.ts` (plan version <x.y.z>). Type-check: <command + result>.
Transports: <list>.

## 5. Migration of renamed and dropped events

| Old event | New event / dropped | Dual-write from - to | Downstream assets updated | Status |
|---|---|---|---|---|
| | | | | |

## 6. Staging validation

Capture method: <Playwright memoryTransport / vendor export / server file transport>
Flows exercised: <list>

```
<paste final `tracking_plan.py validate` output: PASS, coverage n/n>
```

Issues found and fixed during QA:

| Issue | Event | Fix (file:line) |
|---|---|---|
| | | |

## 7. Governance and CI

| Check | Where | Result of first run |
|---|---|---|
| Plan lint | CI job <name> | |
| Breaking-change diff | CI job <name> | |
| Generated code up to date | CI job <name> | |
| CODEOWNERS for the plan | .github/CODEOWNERS | |

GOVERNANCE.md: <path>. Monthly hygiene owner: <name>.

## 8. Open items

- <item, owner, date>
