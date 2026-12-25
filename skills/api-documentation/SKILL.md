---
name: api-documentation
description: Produces API reference and guides from an OpenAPI 3.x spec and the real implementation - operation summaries, parameter and schema descriptions, request and response examples, error catalogs, authentication and pagination guides - and renders them with Redocly, Scalar or a docs site. Includes a stdlib script that scores an OpenAPI file for missing descriptions and examples. Use when documenting a REST API, filling gaps in an OpenAPI spec, writing a getting-started or auth guide for an API, or when consumers keep asking questions the docs should answer.
license: MIT
---

# API documentation

API docs are done when a developer who has never seen the API can authenticate, make a
successful call and handle the likely errors using only the docs, and every example in
them returns what the docs say it returns.

Reference answers "what exactly does this accept and return". Guides answer "how do I
accomplish X". Ship both; generate reference from the spec, hand-write guides.

## Inspect first

```bash
ls openapi.* api/*.yaml **/openapi*.json 2>/dev/null     # find the spec
cat AGENTS.md 2>/dev/null | head -60                      # docs build, lint commands
rg -n "openapi|swagger|redocly|spectral|scalar" package.json pyproject.toml Makefile .github 2>/dev/null
```

Determine where the spec comes from, because that is where edits must go:

| Source of truth | Edit here | Never |
|---|---|---|
| Hand-written YAML spec | The YAML file | Edit generated HTML |
| Generated from code (FastAPI, NestJS `@nestjs/swagger`, springdoc, utoipa, drf-spectacular) | Docstrings, decorators, schema field metadata in code | Hand-edit the emitted JSON; it is overwritten next build |
| No spec at all | Propose generating one from code, or write one; confirm with the user first | Write prose reference that duplicates the code by hand |

For designing or changing the API contract itself, hand off to `$openapi-first`; this
skill documents what exists.

## Workflow

```
- [ ] 1. Locate the spec and its source of truth; read AGENTS.md
- [ ] 2. Score coverage: python3 scripts/openapi_doc_coverage.py <spec.json>
- [ ] 3. Lint: npx @redocly/cli lint <spec> (needs network the first time)
- [ ] 4. Fill gaps in priority order (table below)
- [ ] 5. Capture real examples from a local or sandbox server
- [ ] 6. Write or update the guides: quickstart, auth, errors, pagination, webhooks
- [ ] 7. Render preview and click through every operation
- [ ] 8. Re-run coverage and lint; report what remains
```

### Gap priority

| Priority | Gap | Why first |
|---|---|---|
| 1 | Auth: `securitySchemes` and per-operation `security` | Nobody gets past step one without it |
| 2 | Error responses (4xx/5xx) with schema and example | Consumers spend most debugging time here |
| 3 | Operation `summary` + `description` | Navigation and search depend on summaries |
| 4 | Parameter and property `description`, formats, constraints | Units, ranges, enums, nullability |
| 5 | Request and response `examples` | Copy-paste starting points |
| 6 | `tags` with tag descriptions, `operationId` | Grouping in rendered docs, SDK method names |

## Writing reference content

**Summary**: imperative verb phrase, under ~8 words, no trailing period:
"Create a refund", "List invoices for a customer".

**Description**: what it does, side effects, idempotency, permissions needed, rate-limit
class, and anything surprising. One short paragraph plus bullets.

**Parameters and properties** must state, where relevant:

- Units and format: "Amount in the smallest currency unit (cents for USD)."
- Constraints: `minimum`, `maximum`, `maxLength`, `pattern`, `enum` in the schema, not
  only in prose.
- Defaults and what omission means: "Defaults to 20; maximum 100."
- Nullability and difference between absent and null.
- Which values are case-sensitive, and the time zone of timestamps (prefer RFC 3339 UTC).

```yaml
paths:
  /v1/refunds:
    post:
      operationId: createRefund
      summary: Create a refund
      description: |
        Refunds all or part of a captured payment. Idempotent when you send an
        `Idempotency-Key` header; repeating a request with the same key returns the
        original refund instead of creating a second one.
        Requires the `refunds:write` scope.
      tags: [Refunds]
      parameters:
        - name: Idempotency-Key
          in: header
          required: false
          description: Unique key per logical refund, up to 255 characters. Keys expire after 24 hours.
          schema: { type: string, maxLength: 255 }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/RefundCreate' }
            examples:
              partial:
                summary: Refund 5.00 of a 20.00 payment
                value: { payment_id: pay_9Qx2, amount: 500, reason: requested_by_customer }
      responses:
        '201':
          description: Refund created. `status` is `pending` until the processor confirms.
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Refund' }
        '409':
          description: The payment is already fully refunded.
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
```

OpenAPI 3.1 note: inside a Schema Object prefer `examples` (a JSON Schema array); the
singular `example` is deprecated there. On Media Type, Parameter and Header objects, the
`examples` map of named Example objects is the richer choice and renders as a dropdown.

## Examples that are true

- Capture examples from a running local or sandbox server, then trim. Never invent
  response fields; a made-up field becomes a support ticket.
- Use realistic but fake IDs with the real prefix format (`cus_`, `pay_`), test API keys
  only, and no real customer data.
- Show at least one curl request per operation in guides:

```bash
curl -sS https://api.example.com/v1/refunds \
  -H "Authorization: Bearer $EXAMPLE_API_KEY" \
  -H "Idempotency-Key: 8c1e0d9a-refund-001" \
  -H "Content-Type: application/json" \
  -d '{"payment_id":"pay_9Qx2","amount":500}'
```

- If network is off in the Codex sandbox, run the server locally (read AGENTS.md for the
  command) or mark examples as unverified in the report. Never call production APIs or
  use live keys to capture examples without the user's explicit go-ahead.

## Guides every public API needs

| Guide | Must contain |
|---|---|
| Quickstart | Get a key, first request, expected response, next steps; under 10 minutes |
| Authentication | Scheme, where to get credentials, scopes table, token lifetime and refresh, common 401/403 causes |
| Errors | Error format (RFC 9457 problem details if used), full code catalog with cause and fix, retryable vs not |
| Pagination | Cursor or offset model, page size limits, a loop that fetches all pages |
| Rate limits | Limits per plan, headers returned, 429 handling with backoff |
| Webhooks (if any) | Event list, payload examples, signature verification code, retry schedule |
| Versioning and changelog | How versions are selected, deprecation policy, link to changelog |

## Rendering and linting

```bash
npx @redocly/cli lint openapi.yaml                 # structural + rule-based lint
npx @redocly/cli build-docs openapi.yaml -o dist/api.html
npx @redocly/cli bundle openapi.yaml --ext json -o dist/openapi.json   # single JSON file for tooling
npx @stoplight/spectral-cli lint openapi.yaml      # if the repo uses Spectral rulesets
```

`npx` downloads packages, so it needs network or a pre-installed devDependency. Prefer
the version pinned in the repo's `package.json`. For Scalar or a docs-site integration
(Docusaurus, Starlight, Mintlify), follow the platform's OpenAPI plugin; see `$docs-as-code`.

## Coverage script

```bash
python3 scripts/openapi_doc_coverage.py dist/openapi.json
python3 scripts/openapi_doc_coverage.py openapi.yaml --min 90   # YAML needs PyYAML installed
```

Reports per-category coverage (operation summaries and descriptions, parameter and
property descriptions, examples, documented error responses, security) and lists each
gap with its JSON path. Exits 1 when overall coverage is below `--min` (default 80).
Without PyYAML, bundle to JSON first with the Redocly command above.

## Gotchas

- `description` on a `$ref` sibling is ignored in OpenAPI 3.0 (allowed in 3.1). In 3.0,
  put the description on the referenced schema or wrap with `allOf`.
- Documenting only the 200 response. Every operation needs its realistic 4xx set: 400/422
  validation, 401, 403, 404, 409, 429.
- Enum values listed in prose but not in the schema: SDKs and validators never see them.
- Generated docs from code where the framework hides validation constraints; confirm the
  schema shows `maxLength`, `minimum` and required fields the code enforces.
- Pasting examples captured with a real token or customer email. Scrub before committing.
- Example drift: add a contract test or schema validation of examples (Redocly lint checks
  examples against schemas with its `no-invalid-media-type-examples` rule).

## Verification

- Coverage script at or above the agreed threshold; lint clean or remaining warnings
  listed with reasons.
- Every example validated against its schema and, where possible, reproduced against a
  local server in this session.
- Rendered preview opened; auth, errors and pagination guides linked from the reference.
- A cold read of the quickstart reaches a 2xx response without outside knowledge.

## Report

```markdown
**Spec:** openapi.yaml (OpenAPI 3.1, 42 operations), source of truth: hand-written
**Coverage:** 58% -> 94% (remaining: 3 webhook payload examples, see list)
**Lint:** redocly lint 0 errors, 2 warnings (operation-4xx-response on /health, intentional)
**Examples:** 38 captured from local server; 4 marked unverified (needs sandbox Stripe)
**Guides added:** quickstart.md, authentication.md, errors.md, pagination.md
**Questions:** is `amount` allowed to exceed the original payment for FX adjustments?
```
