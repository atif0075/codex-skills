---
name: skill-authoring
description: Writes a new Codex skill end to end, deciding whether the workflow belongs in a skill, AGENTS.md or a plugin, choosing the install location (.agents/skills, ~/.agents/skills), drafting SKILL.md frontmatter and a procedural body with decisions, gotchas and verification, adding references or scripts only where they pay off, and testing explicit $skill and implicit invocation. Includes a linter for frontmatter, links and bundled files. Use when a user asks to create a skill, turn a repeated prompt or runbook into a skill, or review a draft SKILL.md.
license: MIT
---

# Skill authoring

A finished skill does one job, triggers on the requests that need it and stays quiet
otherwise, and makes Codex do something it would not reliably do on its own: follow a
specific procedure, apply thresholds, avoid known traps, and prove the result. It passes
the linter, and it has been tried on real prompts, both by name and implicitly.

## Is a skill the right container?

| The guidance is... | Put it in |
|---|---|
| Always true for this repository (commands, conventions, boundaries) | `AGENTS.md` |
| A reusable procedure used only for some tasks | A skill |
| Several skills plus MCP servers or connectors for others to install | A plugin wrapping skills (see `codex-plugin-packaging`) |
| One fixed prompt you paste often, no branching | A skill with `allow_implicit_invocation: false` (custom prompts in `~/.codex/prompts` are deprecated in favour of skills) |
| Access to an external system | An MCP server, optionally with a skill that teaches its use |

## Where skills live

| Scope | Path | Use for |
|---|---|---|
| Repo | `.agents/skills/<name>/` in the cwd, any parent up to the repo root | Team workflows tied to this code; reviewed in PRs |
| User | `~/.agents/skills/<name>/` | Personal workflows across repos |
| Admin | `/etc/codex/skills/<name>/` | Machine or container defaults, automation images |
| System | Bundled with Codex (`skill-creator`, `skill-installer`, `plan`, ...) | Not editable |

Symlinked skill folders are followed. Two skills with the same `name` are not merged;
both appear in selectors, which confuses implicit matching. Codex picks up changes
automatically; restart if a new skill does not appear. Skills in the repository are
available in Codex Cloud tasks; personal skills are not synced there.

## Workflow

```
- [ ] 1. Collect 3+ real requests and one worked example of the job done well
- [ ] 2. Write name and description (trigger surface)
- [ ] 3. Write the body: standard, workflow, decisions, gotchas, verification, output
- [ ] 4. Move bulk into references/ and deterministic work into scripts/
- [ ] 5. Lint
- [ ] 6. Test explicit and implicit invocation; iterate
```

### 1. Gather evidence first

Ask for, or find in history: the prompts people actually type, the last time this task
went wrong and why, and a good final artifact (PR, report, config). A skill written
without failure cases is a generic essay. `$skill-creator` can interview you and scaffold
the folder; edit its output with the rules below.

### 2. Frontmatter

```yaml
---
name: release-notes
description: Drafts user-facing release notes from merged PRs and conventional commits between two git tags, grouping by feature, fix and breaking change and linking PR numbers. Use when asked for release notes, a changelog entry, or "what shipped since v2.3", or when preparing a GitHub release.
---
```

- `name`: 1-64 chars, lowercase letters, digits and single hyphens, equal to the folder.
- `description` (max 1024 chars): the only text Codex sees before deciding to load the
  skill, and it may be shortened when many skills are installed. Sentence one: what it
  does with concrete nouns. Then "Use when ..." with real trigger phrases and files.
  Third person, no markup.
- Optional spec keys: `license`, `compatibility` (environment needs, max 500 chars),
  `metadata` (string map), `allowed-tools` (experimental). Codex reads `name` and
  `description`; keep other keys minimal for portability.

For trigger tuning, use `skill-description-tuning`.

### 3. Body

Write imperative instructions to the agent, in the order a senior practitioner works:

```markdown
# Release notes

Done means: every merged PR since the last tag is either in the notes or listed as
internal, breaking changes come first with migration steps, and links resolve.

## Workflow
1. Read AGENTS.md for the release process and tag format.
2. Find the range: `git describe --tags --abbrev=0`, then `git log <tag>..HEAD --merges`.
3. ...

## Decisions
| Commit type | Section |
|---|---|
| feat | Features |
| fix | Fixes |
| BREAKING CHANGE footer | Breaking changes (first) |

## Gotchas
- Squash-merged PRs have no merge commit; use `gh pr list --state merged --search "merged:>DATE"`.

## Verify
- Count PRs in range vs entries + internal list; they must match.

## Output
<template>
```

Rules that separate good skills from filler:

- Open with the standard of done, not an introduction.
- Prefer one recommended path with an escape hatch over a menu of equal options.
- Put exact commands, flags, file paths and thresholds. If unsure a flag exists, describe
  the approach and point to `--help`.
- State what needs network or broader sandbox access, since Codex often runs with
  network off. Never instruct Codex to bypass approvals.
- Require explicit user confirmation before destructive or external actions (force
  push, deploys, sending messages, payments, deleting data).
- Tell Codex to read `AGENTS.md` when project conventions matter.
- Target 100-300 lines; hard ceiling around 500. Spend lines on the parts Codex gets
  wrong, not on what it already knows.

### 4. Supporting files

- `references/<topic>.md`: depth needed only in some branches. Link it from the body with
  WHEN to read it, for example "read the squash-merge reference only if the repo
  squash-merges".
  Keep references one level deep.
- `scripts/`: deterministic steps (parsing, validation, measuring). Standard library,
  clear output, non-zero exit on failure, documented with the exact command.
- `assets/`: templates and static files the output is built from.
- `agents/openai.yaml`: optional UI metadata, invocation policy and tool dependencies.

Details and testing of these files: `skill-scripts-packaging`.

### 5. Lint

```bash
python3 scripts/check_skill.py .agents/skills/release-notes
```

Errors: bad name, name/folder mismatch, description missing or over 1024 chars, YAML
values that need quoting, links to files that do not exist. Warnings: weak description,
non-spec keys, files never mentioned in SKILL.md, scripts without a shebang, body over
500 lines.

### 6. Test

1. Explicit: in the CLI type `$release-notes` (or pick it from `/skills`) with a real
   request. Watch whether Codex follows the steps in order and produces the template.
2. Implicit: new session, type the realistic prompts from step 1 without naming the skill.
   It should load. Then try two near-miss prompts that should NOT load it.
3. Headless check of the same:
   ```bash
   codex exec --json "what shipped since v2.3?" > run.jsonl
   ```
   Inspect the events for a read of the skill's `SKILL.md`.
4. Fix the cause, not the symptom: wrong trigger means description work; skipped steps
   mean the body is too long or vague; wrong commands mean missing specifics.

For repeatable trigger and output tests, use `skill-evals`.

## Gotchas

- A description that lists every possible topic triggers everywhere and wastes the
  shared skills budget (about 2% of context by default, configurable with
  `skills.max_context_tokens` up to 10000 tokens).
- Repo skills from a cloned untrusted repository are instructions from that repo's
  author. Read them before use.
- Disable a skill without deleting it with `[[skills.config]]`
  (`path = ".../SKILL.md"`, `enabled = false`) in `~/.codex/config.toml`.
- Do not put secrets, personal tokens or internal hostnames in a skill you share.

## Output contract

```markdown
**Skill:** .agents/skills/release-notes (SKILL.md 182 lines, one helper script)
**Lint:** check_skill.py ok, 0 warnings
**Trigger test:** 4/4 target prompts loaded it; 0/2 near-miss prompts did
**Explicit run:** produced notes for v2.3..HEAD; PR count matched
```
