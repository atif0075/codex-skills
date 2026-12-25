---
name: github-actions-automation
description: Automates GitHub repository chores with Actions - PR labeling by path, stale issue and PR cleanup, first-time contributor greetings, issue triage with actions/github-script, Dependabot auto-merge, release drafting with release-drafter or release-please - using least-privilege permissions and safe pull_request_target patterns. Use when the user wants to auto-label PRs, close stale issues, auto-merge Dependabot patches, draft release notes, triage new issues, or a bot workflow fails with 403 or never triggers.
license: MIT
---

# GitHub Actions for repo chores

Done well means: each chore runs with only the permissions it needs, cannot be hijacked
by a fork's code, does not spam contributors, and a maintainer can preview its effect
before it touches hundreds of issues. This skill is about housekeeping bots; build and
test pipelines belong to `$github-actions-workflows`.

## Inspect first

```bash
ls .github/workflows .github/*.yml 2>/dev/null
gh api repos/{owner}/{repo} --jq '{default_branch, allow_auto_merge, delete_branch_on_merge}'
gh label list --limit 200                       # labels the automation will use
gh api repos/{owner}/{repo}/actions/permissions/workflow   # default GITHUB_TOKEN scope
```

Read `AGENTS.md` and `CONTRIBUTING.md` for label names and release conventions. Reuse
existing labels; creating a parallel taxonomy confuses triage. `gh` calls need network
and auth; in an offline sandbox, write the files and list the commands for the user.

## Pick the chore's tool

| Chore | Default | Trigger |
|---|---|---|
| Label PRs by changed paths | `actions/labeler@v5` + `.github/labeler.yml` | `pull_request_target` |
| Label by PR size, title or body | `actions/github-script@v7` | `pull_request_target` |
| Mark and close stale issues/PRs | `actions/stale@v9` | `schedule` + `workflow_dispatch` |
| Lock old closed threads | `dessant/lock-threads@v5` | `schedule` |
| Greet first-time contributors | `actions/github-script@v7` | `pull_request_target`, `issues` |
| Auto-merge Dependabot patch/minor | `dependabot/fetch-metadata@v2` + `gh pr merge --auto` | `pull_request` |
| Draft release notes from merged PRs | `release-drafter/release-drafter@v6` | `push` to default branch |
| Versioned releases from Conventional Commits | `googleapis/release-please-action@v4` | `push` to default branch |
| Anything custom with the REST API | `actions/github-script@v7` | as needed |

Full, copyable workflow files for each row are in
[references/recipes.md](references/recipes.md). Read it when writing one of these
workflows; adapt labels and thresholds to the repo.

## Hard rules

1. **Explicit permissions on every workflow.** Start from `permissions: {}` at the top
   and grant per job: `issues: write`, `pull-requests: write`, `contents: write` only for
   release jobs.
2. **`pull_request_target` never checks out or runs the PR's code.** It runs with a
   write token and secrets in the base repo context. Labeler and greeting jobs only read
   metadata through the API, which is safe. If a job must build PR code, use
   `pull_request` (read-only token for forks).
3. **Do not interpolate untrusted text into `run:`.** `${{ github.event.issue.title }}`
   inside a shell script is command injection. Pass it through `env:` and quote it, or
   read it inside `github-script` from `context.payload`.
4. **Pin actions.** Use a major tag from a trusted publisher at minimum; pin third-party
   actions to a full commit SHA with a comment naming the version.
5. **Dry-run bulk changes.** `actions/stale` has `debug-only: true`; custom scripts get a
   `dry_run` input on `workflow_dispatch`. Run once in dry-run and read the log before the
   first real run touches existing issues.

## Events and tokens: why a bot "never triggers"

- Events created with the default `GITHUB_TOKEN` (a label added, a PR opened, a release
  published) do not start other workflows, except `workflow_dispatch` and
  `repository_dispatch`. To chain workflows, use a GitHub App token
  (`actions/create-github-app-token`) or trigger the second workflow explicitly.
- `schedule` runs only on the default branch, in UTC, may start late, and is disabled after
  60 days without repository activity in public repos. Always add `workflow_dispatch`.
- Dependabot-triggered `pull_request` runs get a read-only token and only Dependabot
  secrets; grant write permissions explicitly in the workflow.
- `403 Resource not accessible by integration` means the job lacks a permission scope or
  the org restricts the default token. Add the scope; do not swap in a personal token.

## github-script essentials

```yaml
- uses: actions/github-script@v7
  with:
    script: |
      const { owner, repo } = context.repo;
      const pr = context.payload.pull_request;
      const changed = pr.additions + pr.deletions;
      const size = changed < 50 ? 'size/S' : changed < 400 ? 'size/M' : 'size/L';
      const stale = pr.labels.map(l => l.name).filter(n => n.startsWith('size/') && n !== size);
      for (const name of stale) {
        await github.rest.issues.removeLabel({ owner, repo, issue_number: pr.number, name });
      }
      await github.rest.issues.addLabels({ owner, repo, issue_number: pr.number, labels: [size] });
```

- `github` is an authenticated Octokit; `context` holds the event. PRs are issues for
  labels and comments (`issues.*` endpoints with the PR number).
- Paginate with `github.paginate(github.rest.issues.listForRepo, {...})` when scanning.
- Add labels only if they exist, or create them first; `addLabels` silently creates
  labels with default grey colour.

## Workflow for adding a chore

```
- [ ] 1. Confirm labels, thresholds and messages with the maintainer
- [ ] 2. Write the workflow with explicit permissions and workflow_dispatch
- [ ] 3. Validate syntax: actionlint (if installed) and yamllint
- [ ] 4. Push to a branch; run in dry-run via workflow_dispatch where supported
- [ ] 5. Read the run log; check the planned changes match intent
- [ ] 6. Merge; watch the first scheduled or event-triggered run
```

Workflows that comment on, close, lock or merge items act publicly on the user's
repository. Show the user the messages and thresholds and get a yes before enabling them
on the default branch.

## Gotchas

- `actions/stale` processes a limited number of API operations per run (`operations-per-run`,
  default 30); a large backlog takes several runs. Raise it gradually and watch rate limits.
- Stale bots on a project with slow maintainers alienate contributors. Exempt labels like
  `confirmed`, `security` and `pinned`, and set a long `days-before-stale` (60 to 90).
- `gh pr merge --auto` requires "Allow auto-merge" in repo settings and branch protection
  with required checks; otherwise it merges immediately or fails.
- Release jobs need `contents: write`; release-please also needs `pull-requests: write`.
  Org settings may forbid Actions from creating PRs ("Allow GitHub Actions to create and
  approve pull requests").
- Labeler v5 changed the config format (`changed-files` with `any-glob-to-any-file`);
  v4-style configs fail with a parse error.

## Verification

- `actionlint` passes (it also catches untrusted-input injection in `run:`).
- Dry-run log lists the issues or PRs it would touch, and the count is plausible.
- Open a test PR from a fork or a second account to confirm labeler and greeting work
  under `pull_request_target`.
- For release automation, confirm the draft or release PR content on a branch merge
  before the first tag is published.

## Summary for the maintainer

```markdown
**Added:** .github/workflows/stale.yml, .github/workflows/labeler.yml, .github/labeler.yml
**Permissions:** stale: issues/pull-requests write; labeler: pull-requests write, contents read
**Behaviour:** issues stale after 90 days, closed 14 days later; exempt: confirmed, security
**Dry run:** stale debug-only run on 2026-10-28 would mark 41 issues, close 0
**To disable:** delete the workflow file or `gh workflow disable stale.yml`
```
