---
name: developer-portal-launch
description: Plans and launches a developer portal for an API product end to end - information architecture built around the first successful call, self-serve signup and API-key onboarding (key format, hashing, scopes, rotation, test vs live keys), SDKs generated from the OpenAPI spec and tested in CI, a sandbox environment with realistic data and isolation from production, status and changelog pages, and instrumentation that measures time to first call (TTFC) and the onboarding funnel before and after launch. Use when a company is opening its API to external developers or partners, replacing a PDF/wiki of API docs with a real portal, adding self-serve API keys, launching SDKs or a sandbox, or when someone asks "how long does it take a developer to make their first call" and wants it measured and reduced.
license: MIT
---

# Developer Portal Launch

Done well means: a developer who has never heard of the product can sign up, get a sandbox
key, and make a successful call by following the portal alone; the portal's structure is
built around that path; keys are issued, stored and rotated safely; SDKs are generated from
the same OpenAPI spec as the reference and pass a smoke test in CI; the sandbox behaves like
production without touching production data; status and changelog pages exist and are kept
current by process, not heroics; and TTFC and funnel conversion are instrumented, with a
baseline and a post-launch measurement from real events. The work ends with
`templates/report.md` filled in with those numbers and the launch checklist evidence.

## Before you start

| Input | Why | If missing |
|---|---|---|
| OpenAPI spec for the public API | Reference, SDKs, sandbox mocks all derive from it | Produce one first; hand to `$openapi-first`, or run the `api-docs-overhaul` Pro skill if installed |
| API gateway / auth implementation (how keys or OAuth clients are validated today) | Key onboarding design | Read the code; ask the owning team |
| Existing docs and their toolchain | Reuse vs replace | Default to a docs-as-code site in the repo |
| Who the developers are (internal partners, public self-serve, enterprise only) | Decides self-serve signup vs gated access | Ask; it changes Phase 3 |
| Analytics or log access (gateway logs, product analytics) | TTFC measurement | Instrument first (Phase 2); no baseline without data |
| Brand, domain and hosting constraints | Portal hosting | Ask |

Hard stops (explicit confirmation required):

- Any change to production authentication, key validation, or rate limits. Design and code
  go through the owning team's review; deploy only with their approval.
- Creating, rotating, or revoking real customer keys, or migrating existing keys to a new
  format. Plan the migration; the owners run it.
- Pointing the sandbox at production data or production third-party accounts (payments,
  email, SMS). Sandboxes use test modes and synthetic data only.
- Publishing SDK packages to public registries (npm, PyPI, Maven Central, RubyGems, Go module
  tags). Prepare and dry-run; the user publishes with their credentials.
- Publishing the portal on the public domain, or sending launch announcements.

## Phase 1: Discover and define the first call

```
- [ ] List the API's resources and pick the "hello world" call: read-only, works with a fresh
      account, returns something recognisable (account, a seeded sample object)
- [ ] Map today's path from "lands on docs" to "first 2xx": every page, form, approval, email
- [ ] Identify blockers that need humans (manual approval, sales call, contract) and whether
      the sandbox can skip them
- [ ] Inventory existing docs, SDKs, Postman collections, status page, changelog
- [ ] Note the auth model: API keys, OAuth 2.0 client credentials, OAuth authorization code, mTLS
```

Walk the current path yourself in a clean browser profile and time it. That walk, with
screenshots of each step, is the qualitative baseline.

Exit gate: the first call is chosen and written down, and the current path is mapped with
its timing.

## Phase 2: Instrument and baseline TTFC

Read `references/ttfc-instrumentation.md`. It defines the four events (signup, key_created,
request, first_success), where to emit them (portal backend, gateway logs), and SQL/log
queries to backfill them from existing data.

Emit events with the account id and environment (sandbox/live) and export them as CSV or
JSON Lines. Then:

```bash
python3 scripts/ttfc.py events.csv --window-days 7 --environment sandbox --json out/ttfc-baseline.json
# If your request events have another name:
python3 scripts/ttfc.py events.jsonl --map api_call=request --map account_created=signup
```

The script prints conversion from signup to key to first successful call within the window,
median/P75/P90 for each step, and weekly cohorts. A first call counts only on a 2xx when a
status column is present; 401s and 400s on the way are normal and show up as "any request"
without success.

If there is no data (new API, no logging), the baseline is the timed walk from Phase 1, run
by two people who do not know the API. Label it as a small-sample observation, not a metric.

Exit gate: a baseline exists (event-based or observed) and is written in the report's
"Before" column.

## Phase 3: Information architecture

Read `references/portal-architecture.md` (IA, page types, navigation, search, docs
toolchain choices). The required top-level structure:

```
Home                 one sentence on what the API does, "Get an API key" and "Quickstart" buttons
Quickstart           signup -> key -> first call in one page, curl + one SDK, tested in CI
Guides               authentication, errors, pagination, webhooks, idempotency, rate limits, going live
API reference        generated from the OpenAPI spec, with try-it against the sandbox
SDKs                 per language: install, configure, first call, link to package and source
Changelog            dated entries, breaking changes flagged, RSS/Atom feed
Status               link to the status page; current incident banner on portal pages
Support              how to get help, what to include (request id), response expectations
Dashboard            (authenticated) keys, usage, logs of recent requests, webhooks
```

Rules: the quickstart is reachable in one click from every page; the reference and the SDKs
come from one spec; every code sample is tested (the api-docs-overhaul Pro skill's example
runner, or `$docs-as-code` patterns); search covers guides and reference.

Exit gate: IA approved by the user, with the docs toolchain chosen.

## Phase 4: Authentication and key onboarding

Design the key lifecycle with the API owners. `references/portal-architecture.md` section
"API keys" has the full design; the non-negotiables:

| Decision | Recommendation |
|---|---|
| Format | Prefixed, environment-tagged, high-entropy: e.g. `acme_test_` / `acme_live_` + 32+ random bytes base62. Prefixes make leaks detectable by secret scanners and tell developers which environment they hold |
| Storage | Store only a hash (SHA-256 of the full key is acceptable for high-entropy random keys) plus a short non-secret prefix for lookup and display; never store or log the plaintext |
| Display | Show the full key once at creation; afterwards show prefix and last four characters |
| Scopes | Least privilege by default; the quickstart key's default scope can run the quickstart |
| Environments | Separate test and live keys; test keys only reach the sandbox |
| Rotation | Multiple active keys per account so rotation has overlap; created/last-used timestamps visible |
| Revocation | Immediate, self-serve, audited |
| Leak response | Register the prefix with GitHub secret scanning partner program if eligible; auto-revoke or notify on detection |

Key generation sketch (server side):

```python
import hashlib, secrets

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

def new_api_key(env: str) -> tuple[str, str, str]:
    body = "".join(secrets.choice(ALPHABET) for _ in range(40))      # ~238 bits
    key = f"acme_{env}_{body}"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return key, key[:14], digest            # show key once; store prefix + digest only
```

Validation looks up by digest (constant-time comparison is implicit in an indexed equality
lookup on a hash of a high-entropy secret). For OAuth client credentials, the same lifecycle
rules apply to client secrets. Hand deeper review to `$token-security` or
`$oauth-security-review`.

Onboarding flow targets: signup with email verification (or SSO), no credit card for the
sandbox, the sandbox key created automatically at signup and shown on the first dashboard
screen next to a copy-paste curl that works.

Exit gate: key design reviewed by the API owners; implementation ticketed or done on a branch.

## Phase 5: SDKs from the spec

Generate, do not hand-write, unless a hand-written SDK already exists and is better.

```bash
npx @openapitools/openapi-generator-cli version-manager set 7.10.0   # pin the generator version
npx @openapitools/openapi-generator-cli generate -i openapi.yaml -g typescript-fetch -o sdks/typescript \
  --additional-properties=npmName=@acme/api,supportsES6=true
npx @openapitools/openapi-generator-cli generate -i openapi.yaml -g python -o sdks/python \
  --additional-properties=packageName=acme_api,projectName=acme-api
npx @openapitools/openapi-generator-cli generate -i openapi.yaml -g go -o sdks/go \
  --additional-properties=packageName=acme
```

Pick a generator version that exists when you run it (`version-manager list`) and pin it in
`openapitools.json` so regeneration is reproducible. Commercial generators (Speakeasy,
Stainless, Fern, liblab) produce more idiomatic SDKs with retries and pagination helpers;
present them as an option with the trade-off (cost and vendor dependency vs maintenance
effort). Read `references/sdk-status-changelog.md` for spec hygiene that improves generated
code (operationIds, tags, named schemas, `x-` extensions) and for the SDK CI pipeline.

Every SDK gets a smoke test in CI that runs the quickstart call against the sandbox:

```yaml
# .github/workflows/sdk-smoke.yml (excerpt)
jobs:
  python:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install ./sdks/python
      - run: python examples/python/quickstart.py
        env: { ACME_API_KEY: "${{ secrets.SANDBOX_API_KEY }}", ACME_BASE_URL: "https://sandbox.api.acme.test" }
```

Publishing: build packages and dry-run (`npm publish --dry-run`, `python -m build` +
`twine check dist/*`); the user publishes. Version SDKs with semver independent of the API
version, and record which API spec commit each SDK release was generated from.

Exit gate: SDKs generated, smoke tests green against the sandbox, publish dry-runs pass.

## Phase 6: Sandbox

Design (details in `references/portal-architecture.md`, section "Sandbox"):

| Concern | Requirement |
|---|---|
| Isolation | Separate data store (or tenant partition enforced in the data layer); test keys cannot reach live data |
| Fidelity | Same API version, same validation and error responses as production |
| Seed data | Each new sandbox account gets sample objects the quickstart can read |
| Side effects | Third parties in test mode (payments test keys, email to a sink, no real SMS) |
| Test triggers | Documented magic values to simulate failures (declined card, webhook retry, rate limit) |
| Reset | Self-serve "reset sandbox data" |
| Limits | Rate limits low enough to protect the system, high enough for development; documented |

If a full sandbox is not feasible for launch, a contract-faithful mock (Prism from the spec:
`npx @stoplight/prism-cli mock openapi.yaml`) can back the quickstart, clearly labelled as a
mock; plan the real sandbox as a follow-up because mocks do not catch business-rule errors.

Exit gate: quickstart and SDK smoke tests pass against the sandbox; isolation verified with a
test key attempting a live-only resource (expect 401/403).

## Phase 7: Status page and changelog

- **Status**: hosted (Atlassian Statuspage, Instatus, Better Stack) or self-hosted
  (Upptime on GitHub Actions, Cachet). Components map to what developers call: API (per
  region), webhooks delivery, dashboard/portal, sandbox. Synthetic checks hit the quickstart
  call every minute. Incident templates and who can post. Portal shows a banner during
  incidents.
- **Changelog**: dated entries; categories (added, changed, deprecated, removed, fixed,
  security); breaking changes with migration steps and dates; RSS/Atom feed; link from the
  API reference. Automate drafts from the spec diff (`oasdiff changelog base.yaml head.yaml`)
  and release process; hand pipeline setup to the release-notes-pipeline skill if
  installed, or `$changelog-writing`.
- **Versioning and deprecation policy** page: how versions work, notice periods, `Sunset` and
  `Deprecation` headers if used (RFC 8594 defines `Sunset`).

Exit gate: status page live in staging with components and a synthetic check; changelog page
with at least the launch entry and a working feed.

## Phase 8: Launch and verify

```
- [ ] Clean-profile walkthrough: signup -> sandbox key -> quickstart curl -> SDK call, timed, by someone new
- [ ] All doc samples and SDK smoke tests green in CI
- [ ] Reference generated from the current spec commit; spec lint clean
- [ ] Key lifecycle: create, list, rotate (two active), revoke, last-used timestamp, leaked-key drill
- [ ] Sandbox isolation test passed; reset works
- [ ] Status page components and synthetic checks reporting
- [ ] Changelog and feed live; deprecation policy published
- [ ] Analytics events firing in production for signup, key_created, request, first_success
- [ ] Support path tested: a request id from an error leads support to the log line
- [ ] Accessibility and performance basics of the portal (hand to `$accessibility-testing` if needed)
```

After launch, wait at least one full window (default 7 days) of signups, then:

```bash
python3 scripts/ttfc.py events.csv --window-days 7 --environment sandbox --split <launch-date> --json out/ttfc-after.json
```

The split compares cohorts before and after launch. Cohorts younger than the window are
incomplete; the script warns. Small cohorts are noisy: report counts next to percentages and
avoid conclusions from a handful of signups.

## Phase 9: Proof and report

Fill `templates/report.md`: first-call definition, before/after TTFC and funnel from the
script (or the observed walkthrough if no data), the launch checklist with evidence links,
key design decisions, SDK versions with the spec commit they came from, sandbox fidelity
notes, status components, and the follow-up list ordered by funnel drop-off.

## Pitfalls

- **Docs-first, path-second.** A beautiful reference with a five-step approval process before
  the first key still has a TTFC of days. Fix the path, then polish.
- **Plaintext keys anywhere.** Logs, analytics events, support tools, error messages. Scrub
  them; store hashes.
- **One key type for test and live.** Developers will test against production. Separate
  prefixes and environments.
- **SDK drift.** Hand-patched generated code is overwritten at the next generation. Customise
  through templates or a thin wrapper layer.
- **Sandbox that lies.** A mock that accepts anything teaches developers wrong assumptions that
  fail in production. Same validation, same errors.
- **Vanity TTFC.** Measuring from key creation hides signup friction; measuring "any request"
  hides auth confusion. Report signup to first 2xx, with the intermediate steps.
- **Status page nobody updates.** Tie incident posting to the on-call runbook; automate
  component status from synthetic checks.
- **Unannounced breaking changes.** A changelog entry on release day is not notice. Publish the
  deprecation policy and follow it.
