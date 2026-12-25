---
name: release-notes-pipeline
description: Sets up an automated release-notes pipeline that produces the right notes for each audience from the same source - parses conventional commits and PR labels, groups changes, rewrites customer-facing entries by explicit rules, calls out breaking changes with migration steps, suggests the semver bump, and publishes to CHANGELOG.md, GitHub Releases, the docs site and an in-app "what's new" feed, with a CI check that blocks merges missing a release note. Use when release notes are written by hand at the last minute, the changelog is a raw commit dump customers cannot read, breaking changes keep surprising users, or someone asks to "automate release notes", "generate a changelog", "add a what's new feed" or "enforce conventional commits".
license: MIT
---

# Release Notes Pipeline

Done well means: one command (run locally or by CI on tag) turns the commits and merged PRs
since the last release into developer notes, customer notes and a structured JSON feed;
customer notes contain no internal jargon, every breaking change states what the reader must
do, nothing user-visible ships without a note because CI checks for it at PR time, and the
pipeline has been run against at least the last two real releases with the output compared
to what was actually published. The work ends with `templates/report.md` filled in with that
comparison.

## Before you start

| Input | Why | If missing |
|---|---|---|
| Git repo with tags for past releases | Ranges between releases | Ask how releases are identified (branches, dates); tag retroactively only with approval |
| Hosting (GitHub, GitLab) and `gh` auth if GitHub | PR labels and bodies; GitHub Releases | Commits-only mode works; labels and release-note blocks are unavailable |
| Current release process (who cuts, how often, which tool) | Pipeline fits the existing process | Ask; do not replace release-please/semantic-release/changesets if already in use |
| Audiences and channels: CHANGELOG.md, GitHub Releases, docs site, in-app, email | What to render and where to publish | Default: CHANGELOG.md (developer) and GitHub Release (customer) |
| Commit convention in use | Parsing strategy | Measure it in Phase 1 |

Hard stops (explicit confirmation required):

- Creating or editing tags, GitHub Releases, or publishing to a docs site or in-app feed.
  The script writes files only with `--write`; publishing commands are run by the user or by
  CI after review.
- Rewriting history (`git rebase`, amending pushed commits) to "fix" commit messages. Never.
  Fix forward with PR labels or release-note blocks.
- Enabling a required CI check on the default branch. Propose it; the user enables it in
  branch protection or rulesets.
- Sending release emails or posting announcements. Hand off to `$changelog-to-announcement`
  for drafting; the user sends.

## Phase 1: Discover and measure

```bash
git tag --sort=-creatordate | head -10
PREV=$(git describe --tags --abbrev=0 HEAD^ 2>/dev/null); echo "last tag: $PREV"
git log --no-merges --format='%s' "$PREV"..HEAD | wc -l
# Share of subjects that are conventional commits
git log --no-merges --format='%s' "$PREV"..HEAD \
  | grep -cE '^(feat|fix|perf|refactor|docs|test|build|ci|chore|style|revert)(\([^)]+\))?!?: '
ls .github/release.yml .release-please-manifest.json .changeset cliff.toml .releaserc* 2>/dev/null
gh pr list --state merged --limit 50 --json number,labels --jq '[.[].labels[].name] | group_by(.) | map({(.[0]): length}) | add'
```

Decide the parsing strategy from the measurement:

| Measured | Strategy |
|---|---|
| 80% or more conventional subjects | Commits are the primary source; PR labels override |
| Squash merges with PR titles as subjects | Enforce conventional PR titles (Phase 4); commits follow |
| Mostly free-form commits, consistent PR labels | Labels decide category; PR release-note blocks give customer text |
| Neither | Introduce PR title linting and a release-note block now; backfill the current release by hand |

Also collect the last two published release notes (CHANGELOG sections, GitHub Releases, docs
pages). They are the baseline to compare against in Phase 5.

Exit gate: you know the convention adoption rate, the merge strategy, the existing tooling,
and you have two past releases to replay.

## Phase 2: Define categories, audiences and rules

Read `references/rewrite-rules.md` before configuring. It defines the category table, what
each audience sees, and the customer rewrite rules (verb-first, user benefit, no file names,
no internal ticket ids) with before/after examples.

Default category mapping used by `scripts/release_notes.py`:

| Source | Category | Developer notes | Customer notes |
|---|---|---|---|
| `type!:` or `BREAKING CHANGE:` footer or `breaking-change` label | Breaking changes | Yes | Yes, with "What to do" |
| `security` label or `security:` type | Security | Yes | Yes |
| `feat` or `type:feature`/`enhancement` label | New features | Yes | Yes |
| `fix` or `bug` label | Bug fixes | Yes | Yes |
| `perf` | Performance | Yes | Yes |
| `deprecation` label | Deprecations | Yes | Yes |
| `docs` | Documentation | Yes | No |
| `chore`, `ci`, `build`, `test`, `refactor`, `style`, unknown | Internal | Yes | No |
| `skip-changelog` / `no-release-note` label | Excluded | No | No |
| `audience:internal` label, or release-note block `NONE` | Internal only | Yes | No |

Override with `--label-map labels.json` when the repo uses different label names:

```json
{"skip": ["changelog:skip"], "internal": ["internal"], "breaking": ["semver:major"],
 "categories": {"kind/feature": "feat", "kind/bug": "fix", "area/security": "security"}}
```

Exit gate: the user agrees on categories, label names and which audiences are rendered.

## Phase 3: Generate and replay past releases

Dry run against the previous release range first; nothing is written without `--write`.

```bash
PREV=v1.8.0; CUR=v1.9.0
gh pr list --state merged --base main --limit 500 \
  --search "merged:>=$(git log -1 --format=%cs $PREV)" \
  --json number,title,labels,body,mergeCommit,url > /tmp/prs.json

python3 scripts/release_notes.py --from $PREV --to $CUR --prs /tmp/prs.json --audience developer --version ${CUR#v}
python3 scripts/release_notes.py --from $PREV --to $CUR --prs /tmp/prs.json --audience customer  --version ${CUR#v} --check
python3 scripts/release_notes.py --from $PREV --to $CUR --prs /tmp/prs.json --audience json      --version ${CUR#v} > /tmp/whats-new.json
```

`gh pr list --search "merged:>=DATE"` is a date filter, so it may include PRs merged to the
base branch after the tag; PRs are only used when a commit in the range references them, so
extras are harmless.

Compare with what was actually published for that release:

```
- [ ] Every item in the published notes appears in the generated notes (missing = classification gap)
- [ ] Every generated customer item is something a customer would care about (noise = rule gap)
- [ ] Breaking changes in the published notes match generated "Breaking changes"
- [ ] FLAG lines on stderr reviewed: non-conventional subjects, breaking without migration note, jargon
```

For each miss, fix the rule (label map, release-note block, category), not the output. Repeat
for a second release. Record misses and noise counts per replay; they go in the report.

Customer text quality: the script uses the PR's ```` ```release-note ```` block when present,
otherwise the commit description with the type prefix removed. Lines that look technical
(file names, snake_case identifiers, "refactor", "middleware") are flagged, not silently
published. Rewrite flagged lines in the PR's release-note block, following the rules in the
reference, and re-run. For a backlog of flagged lines on the current release, draft rewrites
for the user to approve; do not publish model-written customer text unreviewed.

Semver: `--current-version 1.9.0` prints the suggested next version (major for breaking,
minor for features, patch otherwise; for 0.x, breaking bumps minor). It is a suggestion; the
release owner decides.

Exit gate: two past releases replayed, misses and noise below what the user accepts, and
every rule change committed.

## Phase 4: Enforce at PR time

Notes are only as good as their inputs. Add checks so inputs arrive with every PR.

PR template section (`.github/pull_request_template.md`):

````markdown
## Release note
<!-- One sentence a customer would understand, starting with a verb or "You can now".
     Write NONE if this change is not user-visible. -->
```release-note

```
````

PR title lint for squash-merge repos, using the widely used `amannn/action-semantic-pull-request`:

```yaml
# .github/workflows/pr-title.yml
name: pr-title
on:
  pull_request_target:
    types: [opened, edited, synchronize, reopened]
permissions:
  pull-requests: read
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: amannn/action-semantic-pull-request@v5
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

Release-note presence check (fails a PR that is user-visible but has an empty block and no
skip label):

```yaml
# .github/workflows/release-note.yml
name: release-note
on:
  pull_request:
    types: [opened, edited, labeled, unlabeled, synchronize]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - name: Require a release note or a skip label
        env:
          BODY: ${{ github.event.pull_request.body }}
          LABELS: ${{ join(github.event.pull_request.labels.*.name, ',') }}
          TITLE: ${{ github.event.pull_request.title }}
        run: |
          case ",$LABELS," in *,skip-changelog,*|*,no-release-note,*) exit 0;; esac
          if echo "$TITLE" | grep -qE '^(chore|ci|build|test|refactor|style|docs)(\(.+\))?: '; then exit 0; fi
          NOTE_TEXT=$(printf '%s' "$BODY" | awk '/```release-note/{f=1;next} /```/{f=0} f' | tr -d '[:space:]')
          if [ -z "$NOTE_TEXT" ]; then
            echo "::error::Add a release note in the PR body or the skip-changelog label"; exit 1
          fi
```

The body and labels go through environment variables, not inline `${{ }}` in the script, so
PR text cannot inject shell commands.

For non-squash repos, add commit linting with commitlint (`@commitlint/config-conventional`)
in CI on the PR's commit range, or switch to squash merges. Hand detailed setup to
`$conventional-commits` if needed.

Exit gate: workflows committed on a branch, and the user knows they must enable them as
required checks.

## Phase 5: Publish

Read `references/publishing.md` for each channel: CHANGELOG.md prepend, GitHub Releases
(`gh release create --notes-file`), GitHub's own `.github/release.yml` categories as an
alternative, docs-site changelog pages, the in-app JSON feed contract, and RSS.

Release-time job (on tag push), as a sketch to adapt:

```yaml
# .github/workflows/release-notes.yml
on:
  push:
    tags: ["v*"]
permissions:
  contents: write
  pull-requests: read
jobs:
  notes:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - name: Build notes
        env: { GH_TOKEN: "${{ github.token }}" }
        run: |
          CUR=${GITHUB_REF_NAME}
          PREV=$(git describe --tags --abbrev=0 "${CUR}^")
          gh pr list --state merged --limit 500 --json number,title,labels,body,mergeCommit,url > prs.json
          python3 scripts/release_notes.py --from "$PREV" --to "$CUR" --prs prs.json --audience customer --version "${CUR#v}" --out notes-customer.md --write
          python3 scripts/release_notes.py --from "$PREV" --to "$CUR" --prs prs.json --audience json --version "${CUR#v}" --out whats-new.json --write
      - name: Create GitHub release as draft for human review
        env: { GH_TOKEN: "${{ github.token }}" }
        run: gh release create "$GITHUB_REF_NAME" --draft --title "$GITHUB_REF_NAME" --notes-file notes-customer.md whats-new.json
```

Creating the release as `--draft` keeps a human in the loop; the release owner edits and
publishes. Copy the script into the repo (`scripts/release_notes.py`) so CI does not depend
on this skill.

If the repo already uses release-please, semantic-release, changesets or git-cliff, keep it
for versioning and the developer changelog, and use this pipeline only for the customer and
JSON outputs (or configure the existing tool's templates with the same rules).

## Phase 6: Proof and report

Fill `templates/report.md`:

- convention adoption rate before (Phase 1) and the checks now enforcing it,
- replay results for two past releases: published items, generated items, misses, noise,
  flags, with the rule changes that fixed them,
- current release: counts per category per audience, breaking changes with migration notes,
- publishing channels wired and whether each was exercised (dry run or real, by whom).

## Pitfalls

- **Raw commit dumps as customer notes.** "fix: handle nil in resolver" means nothing to a
  customer. Customer notes come from release-note blocks or rewritten, flagged lines.
- **Breaking changes without instructions.** "Removed v1 endpoint" is not enough; say what
  to use instead and by when. The script flags breaking entries without a migration note.
- **Rewriting history to fix messages.** Never. Labels and release-note blocks fix forward.
- **Squash merges ignoring PR titles.** If the squash subject is the PR title, lint the PR
  title; linting individual commits does nothing.
- **Security fixes described in exploitable detail** before users can upgrade. Coordinate
  wording with whoever handles disclosure; "Fixed a security issue in file uploads; upgrade
  recommended" is often enough until an advisory is published.
- **Two sources of truth.** If release-please writes CHANGELOG.md and this pipeline also
  prepends to it, entries double. Pick one writer per file.
- **`pull_request_target` with checkout of PR code.** The title lint above does not check out
  code, which is what makes `pull_request_target` safe there. Do not add a checkout step to it.
- **Publishing model-written prose unreviewed.** Drafts are proposals; the release owner
  approves customer text.
