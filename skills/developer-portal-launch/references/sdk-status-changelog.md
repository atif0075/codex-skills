# SDKs, status page and changelog

Read in Phase 5 (SDKs) and Phase 7 (status and changelog).

## Spec hygiene for good generated SDKs

Generated code quality follows spec quality.

| Spec element | Effect on SDKs | Fix |
|---|---|---|
| `operationId` | Becomes the method name | Unique, verb-first, camelCase: `listWidgets`, `createWidget` |
| `tags` | Groups methods into service classes | One primary tag per operation |
| Inline schemas | Generated as `InlineResponse200` and similar | Name every schema in `components/schemas` |
| `oneOf` / `anyOf` without discriminator | Weak typing, union handling bugs | Add `discriminator` with `propertyName` and mapping |
| Missing `required` | Every field optional in typed languages | Mark required fields |
| `nullable` / `type: [string, "null"]` | Null handling | Be explicit; OpenAPI 3.1 uses type arrays |
| Enums without names | Ugly identifiers | `x-enum-varnames` (openapi-generator) or descriptive enum values |
| Pagination | Generators do not infer it | Document the pattern; add helpers in a wrapper or use a generator extension |
| Error schemas | Generic exceptions | Shared `Error` schema on all 4xx/5xx responses |

Lint before generating:

```bash
npx @redocly/cli lint openapi.yaml
```

## openapi-generator setup

```bash
npx @openapitools/openapi-generator-cli version-manager list        # available versions
npx @openapitools/openapi-generator-cli version-manager set 7.10.0  # writes openapitools.json
npx @openapitools/openapi-generator-cli config-help -g python       # generator options
```

Use a config file per language so regeneration is one command:

```yaml
# sdks/python/config.yaml
generatorName: python
inputSpec: openapi.yaml
outputDir: sdks/python
additionalProperties:
  packageName: acme_api
  projectName: acme-api
  packageVersion: 1.4.0
```

```bash
npx @openapitools/openapi-generator-cli generate -c sdks/python/config.yaml
```

Customise via templates (`-t templates/python`) or a thin hand-written wrapper package that
adds retries, pagination helpers and nicer configuration on top of the generated client.
Never hand-edit generated files; use `.openapi-generator-ignore` for files you own.

## SDK CI pipeline

On every spec change:

1. Lint the spec; run `oasdiff breaking` against the last released spec.
2. Regenerate all SDKs; fail if the working tree differs from the committed generated code
   (forces regeneration to be committed with the spec change).
3. Build and unit test each SDK.
4. Smoke test each SDK against the sandbox with the quickstart example.
5. On release tag: build packages, dry-run publish, attach artifacts; a human publishes.

Dry-run commands:

```bash
(cd sdks/typescript && npm ci && npm run build && npm publish --dry-run)
(cd sdks/python && python -m build && python -m twine check dist/*)
(cd sdks/go && go vet ./... && go test ./...)
```

Version SDKs with semver. A breaking spec change produces a major SDK release; record the spec
commit in each SDK's changelog.

## Status page

Components developers care about:

- API (per region if multi-region)
- Sandbox API
- Webhooks delivery
- Developer portal and dashboard
- Authentication / OAuth server

Synthetic checks: every minute, run the quickstart call against each region and the sandbox;
alert on failures and latency thresholds; update component status automatically where the
status tool supports it (most hosted tools accept updates via API or monitor integrations).

Incident process: templates for investigating / identified / monitoring / resolved; on-call
runbook step to post within an agreed time; post-incident report for major incidents.

Options: Atlassian Statuspage, Instatus, Better Stack (hosted); Upptime (GitHub Actions +
GitHub Pages, open source); Cachet (self-hosted, open source). Host the status page on
infrastructure independent of the API so it stays up when the API is down.

## Changelog

Entry format:

```markdown
## 2026-11-15

### Added
- `GET /v1/invoices/{id}/pdf` returns an invoice as PDF.

### Deprecated
- `GET /v1/reports/legacy` is deprecated and will be removed on 2027-05-15. Use `GET /v1/reports`.
  Responses now include `Deprecation` and `Sunset` headers.

### Fixed
- `POST /v1/widgets` returns 409 instead of 500 when `external_id` is reused.
```

- Dated entries, newest first; API version noted if the API is versioned.
- Breaking changes and deprecations always include the date and the migration path.
- Publish an RSS/Atom feed; developers subscribe.
- Draft entries from `oasdiff changelog base.yaml head.yaml` plus release notes; a human edits.

## Versioning and deprecation policy (publish as a page)

- How versions are expressed (URL `/v1`, header, or date-based version header).
- What counts as breaking (removing fields or operations, adding required parameters,
  changing types or error codes) vs non-breaking (adding optional fields, new operations,
  new enum values if clients are told to tolerate them).
- Notice period for deprecations and how notice is given (changelog, email to account owners,
  `Deprecation`/`Sunset` response headers).
- Support window for old versions.
