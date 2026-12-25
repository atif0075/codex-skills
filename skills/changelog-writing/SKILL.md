---
name: changelog-writing
description: Writes and maintains CHANGELOG.md in the Keep a Changelog format - an Unreleased section, Added, Changed, Deprecated, Removed, Fixed and Security groups, ISO dates, compare links - with entries written for the people upgrading rather than copied commit subjects, and chooses between curated entries, changesets, towncrier fragments and git-cliff generation. Includes a linter script. Use when asked to update or create a changelog, add an entry for a PR, turn commits into a changelog for a release, set up changesets or towncrier, or clean up a messy CHANGELOG.
license: MIT
---

# Changelog writing

A good changelog lets a user decide in two minutes whether an upgrade affects them and
what they must do. Every entry describes an effect a user can observe, breaking changes
and required actions are impossible to miss, and the file is in a predictable format
that tools and humans can both parse.

## The format (Keep a Changelog 1.1.0)

```markdown
# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `export --format parquet` writes Parquet files directly (#212).

## [2.0.0] - 2026-03-01

### Removed
- **Breaking:** `createRetryingClient()` is gone; pass `retries` to `createClient()`
  instead. See the [2.0 migration guide](docs/migrate-2.md).

### Fixed
- Requests that receive HTTP 429 now wait for the `Retry-After` interval instead of
  retrying immediately (#201).

[Unreleased]: https://github.com/acme/tool/compare/v2.0.0...HEAD
[2.0.0]: https://github.com/acme/tool/compare/v1.9.3...v2.0.0
```

Rules:

- Newest version first; `## [Unreleased]` always at the top.
- Version headings: `## [X.Y.Z] - YYYY-MM-DD` (ISO 8601 date, the release date).
- Only these groups, in this order: Added, Changed, Deprecated, Removed, Fixed, Security.
  Omit empty groups.
- Link references at the bottom for every version (compare URLs).
- Yanked releases keep their section with ` [YANKED]` after the date.

## Writing entries

| Bad (commit-speak) | Good (user effect) |
|---|---|
| `fix: handle nil in parseOpts` | `--config` with an empty file no longer crashes; defaults are used instead. |
| `refactor auth middleware` | (omit: no user-visible change) |
| `bump lodash to 4.17.21` | `Security`: updated lodash to 4.17.21 to address CVE-2021-23337 (prototype pollution). |
| `feat(api): add cursor` | `GET /v1/orders` accepts `cursor` for stable pagination; `page` still works. |
| `BREAKING: rename env var` | **Breaking:** `APP_DB_URL` is now `DATABASE_URL`. Rename it in your environment before upgrading. |

Guidelines:

- Lead with the thing the user touches (command, endpoint, option, screen), then the effect.
- Past or present tense consistently; full sentences; no internal ticket jargon.
- Breaking entries start with `**Breaking:**`, say what to do, and link migration docs.
  They go in Changed or Removed, and also in the release notes summary.
- Reference the PR or issue (`(#201)`) for readers who want detail; credit external
  contributors (`Thanks @handle`).
- Leave out refactors, CI changes, test-only changes and dependency bumps with no user
  effect. A changelog is not a commit log.
- One entry per user-visible change, even if it took ten commits; several entries if one
  PR changed several visible things.

## Curated vs generated

| Situation | Approach |
|---|---|
| Small project, few contributors | Curated: edit `[Unreleased]` in every user-facing PR |
| Many concurrent PRs, conflicts on CHANGELOG.md | Fragments: changesets (JS) or towncrier (Python), one file per PR, merged at release |
| Strict Conventional Commits already enforced | Generate a draft with git-cliff or release-please, then edit wording by hand |
| Monorepo with independently versioned packages | changesets (per-package bumps and changelogs) |

Generated output is a draft. Commit subjects describe what changed in code; entries must
describe what changed for users. Always edit before release.

### Tools

Installing these needs network; use the version pinned in the repo when present.

```bash
# changesets (npm workspaces/pnpm)
npx changeset                 # interactive: pick packages, bump type, write summary -> .changeset/*.md
npx changeset version         # consumes fragments, bumps versions, writes CHANGELOG.md
# towncrier (Python): fragments named <issue>.<type>.md in the configured directory
towncrier create 212.feature.md --content "Export to Parquet with --format parquet."
towncrier build --version 2.1.0 --draft     # preview without deleting fragments
# git-cliff: draft from Conventional Commits
git cliff --unreleased --tag v2.1.0 --prepend CHANGELOG.md
```

Never let `changeset version`, `towncrier build` or a release bot rewrite an existing
released section. Released entries are history; correct them only for factual errors,
and say so.

## Workflow

### Adding an entry for a PR

```
- [ ] Read AGENTS.md / CONTRIBUTING for the project's changelog rule (curated, fragments, generated)
- [ ] Decide if the change is user-visible; if not, say "no changelog entry needed" and why
- [ ] Pick the group (Added / Changed / Deprecated / Removed / Fixed / Security)
- [ ] Write the entry from the user's side; mark breaking changes
- [ ] Run the linter
```

### Preparing a release section

```bash
git log --oneline $(git describe --tags --abbrev=0)..HEAD   # everything since the last tag
gh pr list --state merged --base main --search "merged:>=2026-02-01" --limit 100   # needs network
```

1. Cross-check `[Unreleased]` against merged PRs; add missing user-visible changes.
2. Check that each breaking change matches the version bump (see semantic-versioning).
3. Rename `[Unreleased]` to `[X.Y.Z] - <today>`; add a fresh empty `[Unreleased]` above it.
4. Update the link references: `[Unreleased]` compares the new tag to `HEAD`; the new
   version compares the previous tag to the new tag.
5. Run the linter; commit in the release PR.

## Lint the file

```bash
python3 scripts/check_changelog.py CHANGELOG.md
python3 scripts/check_changelog.py CHANGELOG.md --require-unreleased-entries   # in PR CI
```

The script checks heading format, ISO dates, newest-first SemVer order, allowed group
names, empty groups, duplicate versions and missing link references. It exits 1 on any
problem, so it can gate CI.

## Gotchas

- Dates in US or European format (`03/01/2026`) are ambiguous. ISO only.
- Moving entries from `[Unreleased]` by hand at release time, under pressure, is where
  entries get lost. Rename the heading instead of moving lines.
- Security fixes without a CVE or advisory link leave users unable to judge urgency; link
  the advisory once it is public, and do not describe an unpatched exploit in detail.
- A changelog entry and a marketing announcement are different documents. Keep the
  changelog factual; announcements belong in release notes or a blog post.
- Fragments with the wrong type (feature filed as bugfix) end up in the wrong group;
  review the rendered draft, not just the fragment list.

## Output

When asked to update the changelog, return the diff to `CHANGELOG.md` plus a short note:

```markdown
**Changelog updated:** [Unreleased] +2 entries (Added: Parquet export; Fixed: 429 handling)
**Skipped (no user effect):** refactor of auth middleware, CI cache change
**Linter:** OK
```

## Verification

- `check_changelog.py` passes.
- Every merged user-facing PR since the last tag maps to an entry, and every entry maps to
  a PR or commit.
- Each breaking entry tells the reader what to change, and the version bump is MAJOR (or
  0.x MINOR).
