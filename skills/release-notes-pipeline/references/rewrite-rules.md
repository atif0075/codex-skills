# Audience and rewrite rules

Read in Phase 2 when configuring categories, and in Phase 3 when rewriting flagged lines.

## Audiences

| Audience | Reader | Wants | Excludes |
|---|---|---|---|
| Developer (CHANGELOG.md) | Contributors, integrators, support engineers | Every change, scope, PR link, SHA, breaking details | Nothing except `skip-changelog` |
| Customer (GitHub Release, docs changelog, email) | Users and admins of the product | What they can now do, what was fixed that affected them, what they must do | Internal types, refactors, CI, dependency bumps without user effect |
| In-app (JSON feed) | Users inside the product | One or two lines per change, linkable | Everything not user-visible; usually only features and notable fixes |

## Customer rewrite rules

1. Lead with the user's capability or the fixed symptom, not the code change.
   - Before: `feat(billing): add pdf renderer to invoice service`
   - After: `You can now download any invoice as a PDF from the Billing page.`
2. Fixes describe the symptom the user saw.
   - Before: `fix: handle null pointer in invoice_service.py`
   - After: `Fixed an error that stopped some invoices from opening when the customer had no billing address.`
3. Use the product's UI names (page names, button labels), not internal module names.
4. No file names, function names, snake_case or camelCase identifiers, ticket ids or
   internal service names. The script flags common forms.
5. One sentence, two at most. Present tense or "You can now ...". No trailing period debates:
   pick one style and keep it.
6. Performance: state the user-visible effect with a measured number only if it was measured
   ("Search results load faster on large workspaces"; add "up to 2x" only with a benchmark to
   cite).
7. Security: say that something was fixed and whether action is needed; do not describe the
   exploit before an advisory is published.
8. Breaking changes always have three parts: what changed, who is affected, what to do (with
   a link to a migration guide when longer than two lines). Include the date or version when
   the old behaviour stops working if there is a deprecation window.
9. Deprecations state what is deprecated, the replacement, and the removal version or date.
10. Group related small fixes into one line rather than listing ten micro-fixes
    ("Fixed several display issues in the calendar view.") only when none is individually
    important to customers.

## Developer changelog conventions

- Keep a Changelog style headings are fine; this pipeline uses categories above. Keep one
  style across the file.
- Each entry: optional bold scope, description, PR link, short SHA.
- Breaking entries carry the full `BREAKING CHANGE:` footer text.
- Newest release at the top, an `Unreleased` section only if the team maintains it by hand.

## Breaking change detection beyond commit messages

Commit markers rely on authors. Add mechanical checks where possible and feed findings into
the PR's `breaking-change` label:

| Surface | Check |
|---|---|
| HTTP API (OpenAPI) | `oasdiff breaking base.yaml head.yaml --fail-on ERR` |
| npm library | `npx @arethetypeswrong/cli --pack` for types; API Extractor reports for public API |
| Go module | `gorelease` (golang.org/x/exp/cmd/gorelease) |
| Rust crate | `cargo semver-checks` |
| Protobuf | `buf breaking --against '.git#branch=main'` |
| Database | Migrations that drop or rename columns used by other services |

## Semver suggestion

- Any breaking change: major (for 0.x versions, minor).
- Otherwise any feature: minor.
- Otherwise: patch.

Products that are not libraries (web apps) often use calendar or marketing versions. The
suggestion is still useful as a signal of release risk.

## JSON feed contract (in-app)

```json
[
  {
    "version": "2.4.0",
    "date": "2026-10-28",
    "category": "feat",
    "text": "You can now download any invoice as a PDF.",
    "breaking": false,
    "migration": null,
    "pr": 1234,
    "sha": "1a2b3c4"
  }
]
```

The app should key "seen" state by version, show at most a handful of items, and link to the
full docs changelog. Keep `text` plain (no markdown) unless the app renders it.
