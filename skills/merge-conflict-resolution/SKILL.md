---
name: merge-conflict-resolution
description: Resolves git merge, rebase and cherry-pick conflicts by intent rather than by picking a side - reading base, ours and theirs with zdiff3, handling the ours/theirs inversion during rebase, regenerating lockfiles (npm, pnpm, Yarn, uv, Poetry, Go, Cargo) and generated files instead of hand-merging them, merging parallel migrations, reusing resolutions with rerere, and catching semantic conflicts that produce no markers. Use when a merge or rebase stops with conflicts, a lockfile or snapshot conflicts, or a merge compiled but broke behaviour.
license: MIT
---

# Merge conflict resolution

A conflict is resolved when the result contains the intent of both sides, not just the
text of one, the project builds and its tests pass on the merged result, no conflict
markers remain, and generated files were regenerated rather than spliced by hand.

## First, look before editing

```bash
git status                                     # which operation is in progress
git diff --name-only --diff-filter=U           # conflicted paths
git config merge.conflictStyle zdiff3          # show the common base inside markers (Git 2.35+)
git checkout --conflict=zdiff3 -- <path>       # re-render an existing conflict with the base
```

Understand why each side changed the code before choosing:

```bash
git log --merge --oneline -- <path>            # commits from both sides touching the path
git show :1:<path> > "$TMPDIR/base"            # common ancestor
git show :2:<path> > "$TMPDIR/ours"            # stage 2
git show :3:<path> > "$TMPDIR/theirs"          # stage 3
git log -1 --format=%B <sha>                   # read the commit message for intent
```

### Which side is "ours"

| Operation | `ours` / stage 2 | `theirs` / stage 3 |
|---|---|---|
| `git merge feature` (on main) | main, the branch you are on | feature, being merged in |
| `git rebase main` (on feature) | main plus already-replayed commits | your feature commit being replayed |
| `git cherry-pick <sha>` | current branch | the picked commit |

The rebase inversion causes most wrong resolutions. Say out loud which side is yours
before using `--ours` or `--theirs`.

## Resolve by conflict type

| Pattern in the hunk | Resolution |
|---|---|
| Both sides added different lines at the same spot (imports, list entries, routes) | Keep both; order them by the file's convention; remove duplicates |
| One side changed logic, the other reformatted or renamed | Take the structural change, then re-apply the logic change by hand |
| One side moved or extracted code, the other edited it in the old place | Apply the edit to the code's new location; delete the old copy |
| Same line changed differently for different reasons | Combine both intents; if incompatible, ask the user which wins |
| Modify/delete (one side deleted the file) | Find out why it was deleted; usually port the modification to wherever the code went |
| Both sides fixed the same bug differently | Keep one fix, not both; prefer the one with a test |

Edit the file to the final intended content, remove every marker, then:

```bash
git add <path>
rg -n '^(<<<<<<<|=======|>>>>>>>|\|\|\|\|\|\|\|)( |$)' .   # no markers anywhere
git diff --cached --check                                  # also flags leftover markers
```

## Files you regenerate, never hand-merge

### Lockfiles

Resolve the manifest (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`) first,
then let the tool rebuild the lockfile. Most of these need registry access, which may need
network approval in the Codex sandbox.

| Lockfile | Command after the manifest is resolved |
|---|---|
| `package-lock.json` | `npm install` (npm resolves lockfile conflict markers itself) |
| `pnpm-lock.yaml` | `pnpm install` (pnpm resolves lockfile conflicts on install) |
| `yarn.lock` (Berry) | `yarn install` |
| `uv.lock` | `uv lock` |
| `poetry.lock` | `poetry lock` (Poetry 1.x: `poetry lock --no-update`) |
| `go.sum` | keep both sides' lines, then `go mod tidy` |
| `Cargo.lock` | `git checkout --theirs Cargo.lock` (or ours), then `cargo metadata >/dev/null` to re-sync |
| `Gemfile.lock` | `bundle lock` |

Do not delete the lockfile and regenerate from scratch; that upgrades every dependency.
Check afterwards that only expected packages changed: `git diff --cached --stat`.

### Other generated output

- Codegen (GraphQL types, protobuf stubs, ORM clients, OpenAPI clients): resolve the
  source schema, re-run the generator from `AGENTS.md` or `package.json` scripts.
- Built assets and minified bundles committed to the repo: rebuild.
- Test snapshots: resolve the code, re-run the tests with the update flag (`-u`), and
  review the snapshot diff like code.
- Changelogs: keep both entries in the right section.

### Database migrations

Two branches each adding a migration create parallel heads even without a textual conflict:

```bash
alembic heads                        # more than one head means a merge migration is needed
alembic merge heads -m "merge heads"
python manage.py makemigrations --merge     # Django
```

Sequential numbered migrations with the same number: renumber the one that has not been
deployed anywhere, after confirming with the user.

## Semantic conflicts (no markers, still broken)

Git merges text, not meaning. A clean merge can still break when one side renamed a
function and the other added a call to the old name, changed a default the other relies
on, or added an enum value the other's exhaustive switch does not handle. Always run the
build, type checker and tests after a merge, even a clean one. Review what the
resolution itself introduced:

```bash
git show --remerge-diff <merge-sha>   # Git 2.36+: how the committed merge differs from git's automatic attempt
```

## Continue, abort, repeat

```bash
GIT_EDITOR=true git rebase --continue      # non-interactive: keeps the original message
git commit --no-edit                       # finish a merge with the default message
git cherry-pick --continue
git merge --abort                          # back to the start (or rebase/cherry-pick --abort)
```

For long rebases that hit the same conflict repeatedly, enable rerere so git records and
replays resolutions:

```bash
git config rerere.enabled true
git rerere diff                  # what rerere recorded for the current conflicts
git rerere forget <path>         # drop a wrong recorded resolution
```

rerere replays silently; review its auto-resolved files before continuing, and forget any
resolution you later find wrong.

## Hard rules

- Never resolve a whole conflicted file wholesale with `--ours`/`--theirs` unless you
  have confirmed the other side's changes are fully obsolete.
- Never commit with markers; never use `git add .` to mark everything resolved without
  checking each file.
- Do not force-push the result of a rebase on a shared branch without the user's
  confirmation (`--force-with-lease --force-if-includes` only).
- If both intents cannot be combined, stop and ask the user. Do not silently drop one.

## Verification

- [ ] No conflict markers: the `rg` search above returns nothing.
- [ ] Build, type check and full test suite pass on the merged result.
- [ ] Lockfile diff contains only expected packages.
- [ ] For each conflicted file, `git diff <ours-ref> -- <path>` and
      `git diff <theirs-ref> -- <path>` show that each side's change survived.

## Report

```text
Resolved 5 conflicts rebasing feature/bulk-pricing onto origin/main:
  src/cart.py         main extracted tier logic to tiers.py; re-applied our single-tier cap there
  src/routes.ts       both added routes; kept both, sorted
  package-lock.json   regenerated with npm install after resolving package.json
  tests/__snapshots__ re-recorded; 1 snapshot changed (new route in sitemap)
  migrations/         added alembic merge revision 7c1e2f
Checks: build OK, tsc clean, 512 tests passed. Not pushed.
```
