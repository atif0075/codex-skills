# Portal architecture: IA, API keys, sandbox

Read in Phase 3 (IA and toolchain), Phase 4 (API keys) and Phase 6 (sandbox).

## Information architecture

Organise by what the developer is trying to do (Diataxis: tutorials, how-to guides,
reference, explanation). `$diataxis-docs` covers the method in depth.

| Section | Type | Must contain |
|---|---|---|
| Quickstart | Tutorial | One path to a first 2xx; curl first, one SDK second; expected output; next steps |
| Authentication | How-to + explanation | Key types, where to put the key, test vs live, OAuth flows if any, common 401/403 causes |
| Errors | Reference | Error format, every code with cause and fix, request id usage |
| Pagination, filtering, idempotency, rate limits, webhooks | How-to | Working samples; webhook signature verification code per language |
| Going live | How-to | Checklist from sandbox to production: live key, limits, webhooks, monitoring |
| API reference | Reference | Generated from the spec; try-it console against the sandbox |
| SDKs | Reference | Install, configure, first call, retries/timeouts config, link to source |
| Concepts | Explanation | Object model, environments, versioning |
| Changelog, status, support | Reference | Links from every page footer |

Navigation: global header with Docs, API reference, SDKs, Changelog, Status, Dashboard, and a
persistent "Get API key" button for signed-out visitors.

Search must index guides and reference. Most docs platforms include it (Algolia DocSearch for
Docusaurus, built-in search in Mintlify, Redocly and Scalar).

## Docs toolchain options

| Option | Fits when | Notes |
|---|---|---|
| Docusaurus + docusaurus-plugin-openapi-docs | Team wants an open-source, self-hosted docs-as-code site | React/MDX; generate reference pages from the spec |
| Redocly (Realm / open-source Redoc for reference) | Strong OpenAPI focus, linting, multiple APIs | Commercial portal features; Redoc for static reference |
| Mintlify | Hosted, fast to launch, MDX, API playground | Commercial; config in `docs.json` (older projects `mint.json`) |
| Scalar | Modern reference + client, open source core | Can embed in other sites |
| Backstage / internal portal | Internal APIs only | Not a public developer portal |

Choose by who maintains it and where it is hosted, not feature lists. Keep content in the
repo (MDX/Markdown) so the hosted option can change later.

## API keys

### Format

```
acme_test_6fK2...(40 base62 chars)
acme_live_Qm9x...(40 base62 chars)
```

- Company prefix + environment + random body. The prefix enables secret scanning
  (GitHub secret scanning partner program, gitleaks custom rules) and tells humans which
  environment a key belongs to.
- Body from a CSPRNG (`secrets` in Python, `crypto.randomBytes` in Node), at least 128 bits of
  entropy; 40 base62 characters is about 238 bits.
- Optional checksum suffix (for example CRC32 of the body, base62) lets scanners reject random
  strings that only look like keys, reducing false positives.

### Storage and validation

- Store: `key_id`, `account_id`, `environment`, `prefix_display` (first characters + last 4),
  `sha256(key)`, `scopes`, `created_at`, `last_used_at`, `expires_at`, `revoked_at`,
  `created_by`.
- A fast hash (SHA-256) is appropriate for high-entropy random keys; slow password hashes are
  for low-entropy human passwords and would add latency to every request.
- Lookup by hash with an index; cache validated keys briefly at the gateway with revocation
  propagation in seconds, not minutes.
- Update `last_used_at` asynchronously or at most once per minute per key.

### Lifecycle

| Action | Requirements |
|---|---|
| Create | Show once with a copy button and a warning; default scope sufficient for the quickstart in sandbox |
| List | Name, prefix display, environment, scopes, created, last used |
| Rotate | Create new, deploy, then revoke old; allow at least two active keys |
| Revoke | Immediate; confirm dialog; audit log entry |
| Expire | Optional expiry for live keys; email before expiry |
| Leak | Auto-revoke or notify on secret-scanning hit; documented incident process |

### OAuth

For user-delegated access, use OAuth 2.0 authorization code with PKCE; for server-to-server,
client credentials. Publish the authorization server metadata (RFC 8414) and supported
scopes. Client secrets follow the same lifecycle rules as API keys. `$oauth2-oidc` covers
implementation.

## Sandbox

### Isolation patterns

| Pattern | Pros | Cons |
|---|---|---|
| Separate deployment + separate database | Strongest isolation; can run newer versions early | Cost; drift risk between environments |
| Same deployment, environment column enforced in the data layer (row-level security) | Cheaper; same code | Bugs in enforcement leak data; test thoroughly |
| Mock from spec (Prism) | Instant; no backend work | No business logic; label as mock |

Whatever the pattern, test isolation explicitly: a sandbox key requesting a known live
resource id must get 401/403/404, never data.

### Fidelity

- Same API version and validation as production; deploy sandbox from the same release
  pipeline.
- Same error format and codes.
- Rate limits documented; separate from production limits.
- Webhooks deliver from the sandbox with the same signing scheme, using sandbox signing
  secrets.

### Test data and triggers

- Seed each new account with a few objects the quickstart reads.
- Document magic values that force outcomes, for example amount `4000` triggers a decline,
  email `fail@example.test` triggers a delivery failure, header `Acme-Simulate: rate_limit`
  returns 429. Keep them sandbox-only, enforced server-side.
- Self-serve reset.

### Third parties

All outbound integrations in test mode: payment provider test keys, email to a sink
(Mailpit, a provider's sandbox), SMS disabled or to a test number provider. Verify by config
review and by a test that asserts the sandbox has no live third-party credentials loaded.
