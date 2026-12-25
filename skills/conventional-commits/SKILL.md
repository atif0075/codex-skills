---
name: conventional-commits
description: Writes and enforces Conventional Commits 1.0.0 messages - type, scope, the ! marker and BREAKING CHANGE footers - and sets up commitlint with config-conventional, husky commit-msg hooks, CI range checks, PR-title linting for squash merges, and the release tooling that reads them (semantic-release, release-please, commitizen). Includes a stdlib checker that reports the implied semver bump. Use when a repo requires feat/fix style messages, when adding commitlint, choosing scopes, marking a breaking change, or when automated releases bumped the wrong version.
license: MIT
---

# Conventional Commits

A message is correct when a release tool can derive the right version bump and changelog
entry from it alone, and a human scanning `git log --oneline` can tell what kind of change
each commit is. Enforcement runs locally (hook) and in CI (range or PR title), and both use
the same rules.

## Format

```text
<type>[(<scope>)][!]: <description>

[body: why the change was made, wrapped at 72-100 columns]

[footer(s): Token: value, BREAKING CHANGE: <what breaks and how to migrate>]
```

- `type`: lower case noun from the agreed list. `description`: imperative, lower-case
  start, no trailing period.
- `!` before the colon marks a breaking change. The `BREAKING CHANGE:` footer (exactly
  that, upper case; `BREAKING-CHANGE:` is a synonym) explains it. Use both when the
  migration needs words, which is almost always.
- Footers live in the final paragraph, one per line, `Token: value` or `Token #value`.
  Tokens use hyphens instead of spaces (`Reviewed-by:`, `Refs:`).

## Choosing the type

| The commit... | Type | Default bump |
|---|---|---|
| Adds user-visible capability | `feat` | minor |
| Fixes user-visible incorrect behaviour | `fix` | patch |
| Makes it faster without behaviour change | `perf` | patch |
| Restructures code, no behaviour change | `refactor` | none |
| Only tests | `test` | none |
| Only docs or comments | `docs` | none |
| Formatting, whitespace | `style` | none |
| Build system, packaging, dependencies | `build` | none |
| CI config | `ci` | none |
| Housekeeping that fits nothing else | `chore` | none |
| Reverts an earlier commit | `revert` | depends on what is reverted |
| Anything above that breaks a public contract | add `!` and the footer | major |

Decision rules:

- Classify by effect on users of the artifact, not by effort. Fixing a typo in an error
  message users read is `fix`; fixing a typo in an internal comment is `docs`.
- A dependency bump that fixes a user-facing bug is `fix(deps):`; a routine bump is
  `build(deps):` or `chore(deps):`, whichever the repo already uses (check `git log`).
- "Breaking" means a consumer must change their code, config or data: removed or renamed
  public API, changed defaults, dropped runtime support, changed wire or file formats.
  Internal refactors are never breaking, however large.
- If one commit honestly needs two types, it should be two commits (see git-commit-hygiene).

## Scopes

- Read `AGENTS.md`, `commitlint.config.*` and recent history before inventing scopes:
  `git log --format=%s -200 | sed -nE 's/^[a-z]+\(([^)]+)\).*/\1/p' | sort | uniq -c | sort -rn`.
- In a monorepo, scope = package or app name. Elsewhere, a small set of stable areas
  (`api`, `cli`, `db`, `auth`, `deps`). Ten or fewer; enforce with `scope-enum`.
- Omit the scope rather than inventing a one-off.

## Examples

```text
feat(search): add fuzzy matching for product names

fix(auth): refresh token before expiry instead of after 401

Clients retried every request once after expiry, doubling load at the
top of each hour.

Fixes #1432
```

```text
feat(api)!: require API version header on all requests

BREAKING CHANGE: requests without `Api-Version` now return 400. Send
`Api-Version: 2026-01-01` to keep the previous behaviour.
```

```text
revert: feat(search): add fuzzy matching for product names

This reverts commit 3f2a9c1d. Fuzzy matching doubled p95 latency.
```

## Checking messages offline

`scripts/check_commit_msg.py` validates messages with the standard library only (no
network or npm install needed) and prints the implied bump:

```bash
python3 scripts/check_commit_msg.py --range origin/main..HEAD
python3 scripts/check_commit_msg.py .git/COMMIT_EDITMSG
echo "feat(api): add search" | python3 scripts/check_commit_msg.py -
python3 scripts/check_commit_msg.py --range origin/main..HEAD --scopes api,web,db --require-scope
```

It exits 1 when any message fails, skips merge, `Revert "..."` and `fixup!` messages, and
defaults to the config-conventional type list and 100-character header limit. Use it to
check your own commits before pushing even when the repo has commitlint, since commitlint
may not be installed in the sandbox.

## Enforcing with commitlint (Node projects)

Installing packages needs network access, which may require approval in Codex.

```bash
npm install --save-dev @commitlint/cli @commitlint/config-conventional husky
npx husky init                                   # adds "prepare": "husky" and .husky/
printf 'npx --no -- commitlint --edit "$1"\n' > .husky/commit-msg
```

`commitlint.config.mjs` (use `.mjs` unless `package.json` has `"type": "module"`):

```js
export default {
  extends: ['@commitlint/config-conventional'],
  rules: {
    // [level 0|1|2, 'always'|'never', value]
    'scope-enum': [2, 'always', ['api', 'web', 'db', 'deps', 'release']],
    'body-max-line-length': [1, 'always', 100],
  },
};
```

config-conventional already enforces: lower-case type from the standard list, header
max 100, no trailing period, and rejects sentence-case, start-case, PascalCase and
upper-case descriptions. Do not loosen those without the user's agreement.

Python repos without Node: use commitizen (`cz check --rev-range origin/main..HEAD`) or a
pre-commit `commit-msg` stage hook; hand pre-commit setup to pre-commit-hooks.

## Enforcing in CI

Hooks can be skipped, so CI is the real gate. Check every commit in the PR:

```yaml
- uses: actions/checkout@v4
  with: { fetch-depth: 0 }
- run: npm ci
- run: npx commitlint --from ${{ github.event.pull_request.base.sha }} --to ${{ github.event.pull_request.head.sha }} --verbose
```

If the repo squash-merges, the PR title becomes the commit on the main branch. Then lint
the PR title instead of (or as well as) each commit, and set the repository's squash
default to use the PR title. A dedicated action such as
`amannn/action-semantic-pull-request` does this; pin it to a release.

Dependabot can emit compliant messages:

```yaml
# .github/dependabot.yml, per update entry
commit-message:
  prefix: "chore"
  include: "scope"     # produces "chore(deps): bump ..."
```

## Release tooling that consumes the messages

| Tool | Reads | Notes |
|---|---|---|
| semantic-release | commits since last tag | Fully automated publish; release rules configurable |
| release-please | commits on default branch | Opens a release PR; for 0.x, `bump-minor-pre-major` keeps breaking changes at minor |
| commitizen (`cz bump`) | commits since last tag | Python-friendly; also bumps version files |
| git-cliff | commits | Changelog generation only |

When a release bumped the wrong version, run the checker over the release range to find
the commit whose type or footer was wrong. Fixing it requires rewriting history or
adding a corrective commit; do neither on a shared branch without the user's go-ahead.

## Gotchas

- `BREAKING CHANGE` in the body of a non-final paragraph, or written in lower case, is
  ignored by most parsers. The checker flags both.
- `fix!:` is still major. The `!` wins over the type.
- `feat(api,web):` with a comma is valid for config-conventional but breaks some
  changelog grouping; prefer one scope or none.
- Squash merging discards the individual commit types; only the PR title counts.
- Reverting a `feat` with `revert:` does not undo the minor bump already released.

## Verification

- [ ] `python3 scripts/check_commit_msg.py --range <base>..HEAD` exits 0.
- [ ] The implied bump it prints matches what the user expects for this release.
- [ ] If commitlint was added: a deliberately bad message (`echo "bad" | npx commitlint`)
      fails, and a good one passes.
