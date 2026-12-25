---
name: codeowners-setup
description: Designs and audits GitHub CODEOWNERS files and the branch rulesets that enforce them - last-match-wins ordering, team-based ownership, unowned and shadowed paths, write-access requirements, review load balancing, and Require review from Code Owners in rulesets or branch protection. Includes a linter that checks coverage against git ls-files. Use when adding or restructuring CODEOWNERS, when PRs request the wrong reviewers or none, when code owner review should become required, or when moving review routing to GitLab Code Owners sections.
license: MIT
---

# CODEOWNERS setup

Done well means every tracked path resolves to a team (not a lone person) that has write
access, the file is ordered so the intended rule wins, nobody is auto-requested on changes
they cannot judge, and the default branch actually requires code owner approval through a
ruleset. Prove it with the linter and GitHub's errors endpoint, not by reading the file.

## Workflow

```
- [ ] 1. Inventory: existing CODEOWNERS, rulesets, teams and their repo permissions
- [ ] 2. Map directories to owning teams (from history, not guesses)
- [ ] 3. Write the file: default rule first, specific rules later
- [ ] 4. Lint locally: coverage, dead and shadowed rules
- [ ] 5. Open a PR; check the errors API after merge
- [ ] 6. With user approval, require code owner review in a ruleset
- [ ] 7. Configure team review assignment to spread load
```

### 1. Inventory

```bash
ls .github/CODEOWNERS CODEOWNERS docs/CODEOWNERS 2>/dev/null   # GitHub uses the first found, in this order
gh api repos/{owner}/{repo}/codeowners/errors                   # syntax and unknown-owner errors on the default branch
gh api repos/{owner}/{repo}/teams --jq '.[] | "\(.slug) \(.permission)"'
gh api repos/{owner}/{repo}/rulesets
gh api repos/{owner}/{repo}/branches/main/protection 2>/dev/null   # classic protection, 404 if none
```

These calls need network and a token with repo read access. Read `AGENTS.md` and
`CONTRIBUTING.md` for any stated ownership model before proposing one.

### 2. Find the real owners

Ownership should follow who maintains the code today:

```bash
git log --since=12.month --format='%an' -- services/billing | sort | uniq -c | sort -rn | head
git log --since=12.month --name-only --format= | cut -d/ -f1-2 | sort | uniq -c | sort -rn | head -30
```

Map people to GitHub teams with the user; never invent team slugs. If a directory has no
clear owner, assign the default team and list it as an open question.

## Matching rules that decide who gets requested

- **Last matching line wins.** Later, more specific rules override earlier ones; there is
  no merging of owners across lines.
- Patterns follow gitignore style: `*.js` matches anywhere; `/build/` is anchored to the
  root; `apps/` matches any directory named `apps`; `docs/*` matches direct children
  only, not `docs/a/b.md`; `**/logs` matches at any depth.
- Not supported on GitHub (line is skipped): `!` negation, `[a-z]` ranges, `\#` escapes.
- A pattern with no owners makes those paths explicitly unowned, which is how to carve
  out lockfiles or generated code from a broad rule.
- Owners are `@user`, `@org/team` or an email linked to a GitHub account. Teams must be
  visible and both users and teams need write access, or the line is ignored.
- Paths are case-sensitive. The file has a 3 MB limit.
- GitHub reads CODEOWNERS from the PR's base branch, so edits take effect only after merge.

## File template

```text
# Default: platform team reviews anything not claimed below.
*                               @acme/platform

# Product areas
/apps/web/                      @acme/web
/apps/web/src/payments/         @acme/payments @acme/web
/services/billing/              @acme/payments
/packages/ui/                   @acme/design-system

# Cross-cutting files
*.sql                           @acme/data-platform
/infra/                         @acme/sre
/.github/workflows/             @acme/sre @acme/security

# Generated or tool-owned: no review request
/pnpm-lock.yaml
/apps/web/src/gql/generated/

# Ownership of this file itself
/.github/CODEOWNERS             @acme/eng-leads
```

Ordering rules:

| Situation | Do |
|---|---|
| Broad default | First line, `*` with one team |
| Specific subtree must also involve the parent team | List both teams on the specific line; lines do not merge |
| Extension rule (`*.sql`) should beat directory rules | Put it after them |
| Directory rule should beat an extension rule | Put the directory rule after |
| Lockfiles, snapshots, codegen | Ownerless line at the end so they never trigger requests |
| Security-sensitive paths (auth, CI, infra) | Last, so nothing overrides them |

## Lint before committing

```bash
python3 scripts/check_codeowners.py .                 # syntax, dead rules, shadowed rules, coverage
python3 scripts/check_codeowners.py . --strict        # also fail on unowned files and dead rules (CI)
python3 scripts/check_codeowners.py . --explain apps/web/src/payments/api.ts pnpm-lock.yaml
```

The script reads `git ls-files`, applies last-match-wins, and exits 1 on syntax GitHub
would skip. Treat `SHADOW` lines as bugs: a rule that never wins is either misordered or
redundant. Its matcher approximates GitHub's; confirm surprising results with the errors
API or by opening a test PR. After merge, `gh api repos/{owner}/{repo}/codeowners/errors`
must return an empty `errors` array.

## Enforce with a ruleset

Changing repository rules alters who can merge; show the exact JSON to the user and get an
explicit yes before applying it. Prefer rulesets over classic branch protection: they
stack, can target many branches and show in the UI as reviewable objects.

```json
{
  "name": "default-branch-reviews",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 1,
        "require_code_owner_review": true,
        "dismiss_stale_reviews_on_push": true,
        "require_last_push_approval": true,
        "required_review_thread_resolution": false
      }
    }
  ]
}
```

```bash
gh api repos/{owner}/{repo}/rulesets --method POST --input ruleset.json   # only after approval
```

- With `require_code_owner_review`, a PR touching several areas needs one approval from
  an owner of each matched path.
- An author's own approval never counts. If a path's only owner is one person, their own
  PRs there cannot merge without a bypass. Always own paths with teams of two or more.
- Add bypass actors (an admin role or a release bot) deliberately and sparingly; every
  bypass is a hole in the requirement.
- Rulesets in evaluate mode (log without enforcing) are available on some plans; use it
  to measure impact first when offered.

## Spread the review load

Requesting a whole team pings everyone. In each team's settings, enable code review
assignment (round robin or load balance, one or two reviewers, and skip members who are
busy). This is a UI setting per team; tell the user where it is rather than guessing an
API call.

## GitLab differences

GitLab supports CODEOWNERS in the same three locations with extra features: sections
(`[Backend] @backend-team`), required approval counts per section (`[Database][2]`),
optional sections (`^[Docs]`), and default owners per section header. Enforcement comes
from protected branch setting "Require approval from code owners", available on Premium
and above. Do not paste GitLab section syntax into a GitHub file; GitHub skips it.

## Gotchas

- Individual owners leave or go on leave and block merges. Use teams everywhere.
- Teams with only read access are silently ignored; owner lines then fall through to no
  one. The errors endpoint reports this, the file itself does not.
- A broad `*` default on a monorepo with required owner review makes the platform team a
  bottleneck for every lockfile bump. Carve out tool-owned files.
- Moving directories without updating CODEOWNERS leaves dead rules and unowned code; run
  the linter in CI with `--strict`.
- Draft PRs do not request code owners until marked ready for review.

## Output

```markdown
## CODEOWNERS change
- Coverage: 97.4% -> 100% of tracked files owned (linter output attached)
- New owners: /services/billing/ -> @acme/payments (top 3 committers in 12 months are members)
- Removed: 2 dead rules (/legacy/, /tools/old-cli/)
- Ruleset: `default-branch-reviews` requires code owner review (applied after approval / proposed only)
- Open questions: owner for /scripts/ (no team claims it; defaulted to @acme/platform)
```
