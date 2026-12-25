---
name: api-design-review
description: Reviews proposed APIs before they are built - REST/OpenAPI, GraphQL schemas and gRPC protobuf - for resource modelling, naming consistency, error format, pagination, idempotency, versioning and evolution, auth scopes, rate limits and consumer ergonomics, using Spectral or Redocly lint, oasdiff, buf breaking and GraphQL Inspector to back findings. Use when asked to review an OpenAPI spec, a .proto file, a GraphQL schema or an API design doc, to check a PR that changes a public contract, or to decide whether a change is breaking.
license: MIT
---

# API design review

Done well means the review catches what is expensive to change after the first client
ships: resource shape, identifiers, error contract, pagination, idempotency, evolution
rules and auth model. Each finding names the exact path, field or RPC, explains the
consumer-facing consequence, and proposes the corrected contract. Style nits come last.

## Before reviewing

1. Read `AGENTS.md` and look for an API style guide (`docs/api-guidelines.md`,
   `.spectral.yaml`, `redocly.yaml`, `buf.yaml`). Review against the house rules first;
   general best practice second.
2. Get the contract, not only the code: `openapi.yaml`, `*.proto`, `schema.graphql`, or
   generate it (framework OpenAPI export, `buf build`, schema introspection).
3. Get the base version for diffs: `git show origin/main:api/openapi.yaml > /tmp/base.yaml`.
4. Identify consumers: public third parties, mobile apps (old versions live for years),
   internal services, frontend. Public and mobile consumers raise the bar on
   compatibility.
5. Read one or two existing endpoints in the same API so the review enforces consistency.

## Run the tools first

Automated checks catch the mechanical issues so the human review can focus on design.
These commands download packages on first run; with network off in the sandbox, ask for
approval or skip and note it.

```bash
# OpenAPI
npx @redocly/cli lint api/openapi.yaml
npx @stoplight/spectral-cli lint api/openapi.yaml   # needs a .spectral.yaml, e.g. extends: ["spectral:oas"]
oasdiff breaking /tmp/base.yaml api/openapi.yaml    # Go binary; install via brew or go install

# Protobuf / gRPC
buf lint
buf breaking --against '.git#branch=main'

# GraphQL
npx @graphql-inspector/cli diff /tmp/base.graphql schema.graphql
```

Report tool findings grouped, not one comment each.

## Review passes, in order

| # | Pass | Questions |
|---|---|---|
| 1 | Fit | Does the API serve the actual consumer use cases? Can each key screen or workflow be built without N+1 calls or over-fetching? |
| 2 | Resource model | Are nouns the domain's nouns? Are identifiers opaque, stable strings? Are relationships navigable? |
| 3 | Operations | Right method/mutation/RPC per action; safe and idempotent where they should be; long-running work modelled as an operation resource |
| 4 | Errors | One error shape everywhere (RFC 9457 problem details for HTTP, `google.rpc.Status` with details for gRPC, typed error results or `extensions.code` for GraphQL); machine-readable codes; no stack traces |
| 5 | Collections | Pagination on every list from day one (cursor by default), max page size, stable sort, filtering syntax |
| 6 | Writes and retries | Idempotency keys on creating POSTs and mutations that charge, send or provision; optimistic concurrency (ETag/If-Match or version field) for updates |
| 7 | Evolution | Additive changes possible without a new version? Enums open for new values? Required fields minimal? |
| 8 | Security | Auth scheme declared; per-operation scopes or permissions; object-level authorization implied by the design; no secrets or PII in URLs; rate limits documented |
| 9 | Consistency and naming | Casing, pluralisation, timestamp format (RFC 3339 UTC), money (minor units plus currency), booleans named as states |
| 10 | Documentation | Every operation, field and error has a description and an example a client developer can copy |

Per-protocol checklists with the specific traps for REST, GraphQL and gRPC are in
[references/protocol-checklists.md](references/protocol-checklists.md). Read the section
for the protocol under review before writing findings.

## Breaking change rules

A change is breaking if any existing, correctly written client can fail. Common cases:

| Change | REST/JSON | GraphQL | gRPC/protobuf |
|---|---|---|---|
| Remove or rename a field | Breaking | Breaking (deprecate first) | Breaking; reserve the number and name |
| Add an optional field to a response | Safe if clients ignore unknown fields | Safe | Safe |
| Add a required request field | Breaking | Breaking (new non-null argument without default) | Proto3 has no required; semantic breaks still count |
| Change a field type | Breaking | Breaking | Breaking (wire or JSON incompatibility) |
| Add an enum value | Breaking for clients with exhaustive switches; document enums as open | Breaking for exhaustive clients | Safe on wire; old clients see the unknown number |
| Make a nullable response field non-null | Safe | Safe | n/a |
| Make a non-null response field nullable | Breaking | Breaking | n/a |
| Change default, sort order or pagination semantics | Behavioural break | Behavioural break | Behavioural break |

When a break is needed: add the new shape alongside the old, deprecate with a date
(`Deprecation` and `Sunset` headers for HTTP, `@deprecated(reason:)` in GraphQL,
`deprecated = true` option in proto), measure usage of the old shape, remove after the
date.

## Writing findings

Label severity as in code review: `blocker` (will break clients, lose data, or open a
security hole), `major` (expensive to change after launch), `minor`, `nit`, `question`.

```markdown
**blocker:** `POST /v1/payments` has no idempotency mechanism. A mobile client that
retries after a timeout creates a second payment. Accept an `Idempotency-Key` header,
store the first response for 24 h, and return it on replays with the same key and body.
```

```markdown
**major:** `GET /v1/orders` returns a bare array with no pagination. Adding pagination
later changes the response type and breaks every client. Return
`{ "data": [...], "next_cursor": "..." }` with `limit` (default 50, max 200) now.
```

Propose the corrected contract snippet for every blocker and major.

## Gotchas

- Reviewing the implementation instead of the contract: generated specs often omit
  error responses the code actually returns. Compare a few real responses with the spec.
- Integer ids that leak volume and invite enumeration; prefer opaque string ids, and
  never trust ids in the URL without object-level authorization.
- Floats for money; timestamps without time zone; durations without units in the name.
- Versioning everything up front (`/v1`) is fine, but versioning is not a substitute for
  additive evolution; most changes should never need `/v2`.
- One giant `PATCH` that accepts any field bypasses per-field authorization; check who
  may change each writable field.

## Verification

- Lint and breaking-change tools pass, or each remaining warning is explained.
- For each blocker and major, the proposed snippet validates (re-run the linter on the
  edited spec in a scratch copy).
- Walk two real consumer workflows end to end against the contract and list the calls;
  each workflow should need a small, fixed number of calls.

## Output template

```markdown
## API design review: <API name> (<OpenAPI | GraphQL | gRPC>), base <ref>
**Consumers:** <public, mobile, internal>
**Verdict:** ready | ready after blockers | needs redesign
**Tool results:** redocly 0 errors / 4 warnings; oasdiff: 1 breaking change (listed below)

### Blockers
1. `<path or field>` - <problem>, consequence for clients, proposed contract.
### Major
### Minor and nits (grouped)
### Questions for the API owner
### Not reviewed
<areas skipped, tools not run because network was unavailable>
```
