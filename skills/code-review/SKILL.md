---
name: code-review
description: Reviews someone else's diff or pull request the way a senior engineer does - intent first, then correctness, security, data safety, concurrency, compatibility and tests before style - with every finding tied to a file and line, a concrete failure scenario, a severity label (blocker, major, minor, nit, question) and a suggested fix, written in a respectful tone. Reads PRs with gh pr diff, confirms suspicions by running code, and posts reviews only after approval. Use when asked to review a PR, a branch, a patch or staged changes, or for a second opinion before merging.
license: MIT
---

# Code review

A review is useful when the author can act on every comment without a follow-up
question, the blocking issues are real (each has a concrete way to fail), and nothing
important is buried under nits. Find the bug that would page someone at 3 a.m. before
you mention a variable name.

## Get the change and its context

```bash
gh pr view 123 --json title,body,author,baseRefName,headRefName,additions,deletions,files
gh pr diff 123                              # needs network and gh auth
gh pr checks 123                            # CI state; do not duplicate what CI already caught
git diff origin/main...HEAD                 # local branch: three dots = since merge base
git diff --cached                           # staged changes before a commit
```

To run or test the change locally, `gh pr checkout 123` switches branches; first check
`git status` and ask before touching a dirty working tree. Prefer `git worktree add` to
keep the user's checkout untouched.

Before judging code, establish:

1. **Intent.** What problem does the PR claim to solve? Read the description and linked
   issue. A correct implementation of the wrong thing is the most expensive bug.
2. **Conventions.** Read `AGENTS.md`, `CONTRIBUTING.md` and neighbouring code. Review
   against the repo's standards, not your preferences.
3. **Blast radius.** Which callers, consumers, data and deployments does this touch?
   `rg -n "<changed function>" --type <lang>` to find call sites outside the diff.

## Review passes, in priority order

Make separate passes. Each pass asks one question of the whole diff.

| # | Pass | Ask |
|---|---|---|
| 1 | Correctness | Does it do what the intent says for normal, empty, boundary and error inputs? |
| 2 | Security | Untrusted input reaching queries, shells, paths, templates, redirects, deserialisers? Authz on every new entry point? Secrets in code or logs? |
| 3 | Data safety | Migrations reversible and safe under load? Writes idempotent? Anything that can lose or corrupt data? |
| 4 | Failure and concurrency | Timeouts, retries, partial failure, races, shared mutable state, resource cleanup? |
| 5 | Compatibility | Public API, wire format, config, CLI flags, DB schema: does any existing consumer break? |
| 6 | Tests | Would the tests fail if the new logic were wrong? Are the risky paths covered? |
| 7 | Design | Right layer, right abstraction, duplication of existing helpers, complexity the problem does not need? |
| 8 | Readability | Names, comments that explain why, dead code. Only what linters and formatters do not catch. |

For per-area checklists (SQL migrations, auth, async code, React, Go, Python, Java and
more), read [references/review-checklist.md](references/review-checklist.md) when the diff
touches that area.

## Proving a finding

A suspected bug becomes a finding only with a concrete scenario: specific input or
sequence, the wrong result, and why. Cheap ways to confirm:

- Trace the call path by reading the callers, not just the changed lines.
- Write a throwaway test in a scratch file or worktree that exercises the case; run it.
  Do not commit or push it to the author's branch.
- Check the base branch behaviour too: a problem that predates the PR is not this PR's
  blocker; mention it separately.

If you cannot confirm it, phrase it as a `question`, not a defect.

## Severity

| Label | Meaning | Merge? |
|---|---|---|
| `blocker` | Bug, security hole, data loss, or breaks consumers. Concrete scenario given | No |
| `major` | Likely bug in an edge case, missing test for risky logic, design that will hurt soon | Not without discussion |
| `minor` | Real improvement, low risk if deferred | Author's call |
| `nit` | Taste or polish | Never blocks |
| `question` | You need information to judge | Blocks only until answered |
| `praise` | Something done notably well | - |

Cap nits. More than five nits means you should state the pattern once ("several names
abbreviate `configuration`; prefer full words") instead of commenting on each.

## Writing comments

- Lead with the label, then the problem, the scenario, and a suggested fix:

```markdown
**blocker:** `retry()` re-sends the payment request after a timeout, but the
provider may have processed the first one. A slow 200 followed by a retry charges the
customer twice. Pass the existing `idempotency_key` on retries (see `charge()` line 88).
```

- Talk about the code, not the person: "this loop re-reads the file" rather than
  "you re-read the file". Ask real questions; do not phrase demands as questions.
- Explain why. "Use a set here" teaches nothing; "membership checks on this list are
  O(n) inside an O(n) loop, ~4M operations for the 2k-item case" does.
- Offer code for small fixes with a GitHub suggestion block so the author can apply it:

````markdown
```suggestion
if not items:
    return Decimal("0.00")
```
````

- Do not comment on formatting a formatter would fix, on code outside the diff (unless
  the diff makes it newly wrong), or on preferences the repo does not codify.
- Acknowledge good work briefly and specifically when it is real.

## Verdict

- **Request changes** if any blocker exists.
- **Comment** if majors or questions are open but nothing is proven broken.
- **Approve** when only minors and nits remain; say they are optional.

## Posting the review

Posting is visible to others, so show the review to the user and get a clear yes first.

```bash
gh pr review 123 --comment --body-file "$TMPDIR/review.md"
gh pr review 123 --request-changes --body-file "$TMPDIR/review.md"
gh pr review 123 --approve --body "LGTM, nits optional."
```

Inline comments go through the reviews API in one batch:

```bash
gh api repos/{owner}/{repo}/pulls/123/reviews --method POST --input "$TMPDIR/review.json"
```

```json
{
  "commit_id": "<head sha from gh pr view 123 --json headRefOid>",
  "event": "COMMENT",
  "body": "Summary: one blocker in retry handling, two minors.",
  "comments": [
    { "path": "src/payments/retry.py", "line": 42, "side": "RIGHT", "body": "**blocker:** ..." }
  ]
}
```

`line` must fall inside a diff hunk on that side, or the API returns 422. Use
`start_line` plus `line` for multi-line ranges.

## Output template

When reporting in chat rather than posting:

```markdown
## Review: <PR title> (#123)
**Verdict:** request changes | comment | approve
**Summary:** <2-3 sentences: what the PR does, overall assessment, the main risk>

### Blockers
1. `src/payments/retry.py:42` - <problem>. Scenario: <input -> wrong result>. Fix: <suggestion>.

### Major
### Minor
### Nits
### Questions
### Not reviewed / out of scope
<generated files skimmed, areas you could not run or verify, pre-existing issues noticed>
```

## Gotchas

- Reviewing only the changed lines misses the caller that now passes `None`. Read one
  level out from every changed function signature.
- Deleted code is part of the diff: removed validation, removed tests, removed error
  handling are frequent sources of regressions.
- Green CI proves only what the tests cover. Check that new tests would fail without the
  change, not merely that they exist.
- Large generated diffs (lockfiles, snapshots, codegen) hide hand edits. Spot-check that
  generated files match their generator.
