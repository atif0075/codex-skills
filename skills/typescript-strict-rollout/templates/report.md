# TypeScript strict rollout: evidence report

| Field | Value |
|---|---|
| Repository / packages in scope | |
| TypeScript version | |
| Flags enabled (final) | strict, noUncheckedIndexedAccess, ... |
| Start commit / end commit | |
| Period | |

## 1. Flag sizing (Phase 1)

Measured with `npx tsc -p tsconfig.json --noEmit --pretty false --<flag>` on commit ____.

| Flag | Errors |
|---|---|
| noImplicitAny | |
| strictNullChecks | |
| strictFunctionTypes | |
| strictBindCallApply | |
| strictPropertyInitialization (with strictNullChecks, net) | |
| noImplicitThis | |
| useUnknownInCatchVariables | |
| noUncheckedIndexedAccess | |

Staging plan chosen and why:

## 2. Baselines

| Snapshot date | Reason (from baseline file) | Total errors | Files |
|---|---|---|---|
| | stage 1: ... | | |

## 3. Burn-down

![burn-down](strict-burndown.svg)

| Date | Total | Files | Top codes |
|---|---|---|---|
| | | | |

## 4. Errors fixed

By TS code (first report vs last report):

| Code | Start | End |
|---|---|---|
| | | 0 |

By directory:

| Directory | Start | End | Locked on |
|---|---|---|---|
| | | 0 | |

## 5. Escape hatches

| Measure | Method | Before | After |
|---|---|---|---|
| `any` annotations and `as any` | git grep pattern | | |
| `@ts-ignore` / `@ts-expect-error` / `@ts-nocheck` | git grep | | |
| Non-null assertions | ESLint no-non-null-assertion count / grep approximation | | |

Each escape hatch added during the rollout, with its justification:

| File:line | Kind | Reason |
|---|---|---|
| | | |

## 6. CI and guardrails

| Item | Evidence |
|---|---|
| Ratchet job (file:line) | |
| Deliberate regression run (link, failed as expected) | |
| Required check enabled (date, approved by) | |
| ESLint rules added | |
| Baseline in CODEOWNERS | |

## 7. Final flip

| Check | Result |
|---|---|
| `tsconfig.json` flags (file:line) | |
| `npx tsc -p tsconfig.json --noEmit` | pass, output summary |
| Build | |
| Tests | pass/total |
| CI runs a real type-check (`tsc --noEmit`) | job name |

## 8. PR log

| PR | Scope | Errors removed | Behaviour changes tested |
|---|---|---|---|
| | | | |

All counts were produced by `tsc_ratchet.py` and the commands shown, on the commits listed.
