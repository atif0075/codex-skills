# Developer Portal Launch - Evidence Report

- API product: <!-- name --> Portal URL (staging / production): <!-- -->
- Spec: <!-- path @ commit --> Docs toolchain: <!-- -->
- Prepared by: <!-- Codex session --> Reviewed by: <!-- API owner, DevRel --> Date: <!-- YYYY-MM-DD -->

## 1. First call

- Chosen first call: <!-- e.g. GET /v1/account with a sandbox key -->
- Why: <!-- read-only, works on a fresh account, recognisable output -->

## 2. Time to first call

Source: <!-- event export (ttfc.py) / observed walkthrough (n participants) -->
Command: `python3 scripts/ttfc.py <events> --window-days <n> --environment sandbox --split <date>`

| Measure | Before | After | Notes |
|---|---|---|---|
| Signups in window (n) | | | |
| Signup -> key conversion | | | |
| Signup -> first successful call (activation) | | | |
| Median signup -> key | | | |
| Median key -> first success | | | |
| Median TTFC (signup -> first 2xx) | | | |
| P90 TTFC | | | |
| Accounts with requests but no 2xx (top status codes) | | | |

Observed walkthroughs:

| Run | Who (new to the API?) | Environment | Time | Hesitations / blockers |
|---|---|---|---|---|
| Before | | clean browser + shell | | |
| After | | | | |

## 3. Launch checklist evidence

| Item | Status | Evidence (link, CI job, screenshot) |
|---|---|---|
| IA implemented (quickstart one click from every page) | | |
| Reference generated from spec commit | | |
| All doc samples tested in CI | | |
| Key create / list / rotate / revoke / last-used | | |
| Keys stored hashed; plaintext never logged (checked where) | | |
| Test vs live key separation | | |
| Leak detection (secret scanning registration or rule) | | |
| Sandbox isolation test (sandbox key on live resource -> 401/403/404) | | |
| Sandbox seed data, triggers, reset | | |
| Third parties in test mode in sandbox | | |
| SDK smoke tests green (per language) | | |
| SDK publish dry-runs pass | | |
| Status page components + synthetic checks | | |
| Changelog page + feed | | |
| Versioning and deprecation policy published | | |
| Analytics events firing in production | | |
| Support path with request id tested | | |

## 4. Key design decisions

| Decision | Choice | Reviewed by |
|---|---|---|
| Key format / prefixes | | |
| Hashing and lookup | | |
| Default scopes | | |
| Rotation model | | |
| Auth for user-delegated access | | |

## 5. SDKs

| Language | Package name | Version | Generator + version | Spec commit | Smoke test job | Published by user? |
|---|---|---|---|---|---|---|
| | | | | | | |

## 6. Sandbox

- Isolation pattern: <!-- separate deployment / RLS / mock -->
- Fidelity gaps known: <!-- -->
- Limits: <!-- -->

## 7. Status and changelog

- Status page: <!-- URL, components, synthetic check interval, hosting independent of API? -->
- Changelog: <!-- URL, feed URL, first entries -->

## 8. Follow-ups (ordered by funnel drop-off)

| # | Problem (evidence) | Proposed change | Expected effect (estimate, basis) | Owner |
|---|---|---|---|---|
| 1 | | | | |
