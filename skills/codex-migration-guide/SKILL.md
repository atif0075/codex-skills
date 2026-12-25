---
name: codex-migration-guide
description: Ports another coding agent's setup to Codex, mapping CLAUDE.md, .cursorrules, .cursor/rules, copilot-instructions and similar files to AGENTS.md, slash commands and skills to .agents/skills, MCP JSON to config.toml, permission settings to sandbox, approvals and rules, hooks and subagents to their Codex equivalents, using /import where it fits and verifying each piece. Use when a team moves from Claude Code, Cursor, Copilot, Windsurf or Gemini CLI to Codex, wants both tools to share one instruction file, or asks what /import did and did not bring over.
license: MIT
---

# Migrating an agent setup to Codex

A migration is done when Codex follows the same project rules as the old tool, every
repeated workflow is invocable, MCP servers connect, permissions are at least as tight
as before, and nothing was silently dropped. Copying files is the easy half; verifying
behaviour is the job.

## Inventory first

Run from the repository root and from your home directory, and list what exists:

```bash
ls -a | grep -Ei 'claude|cursor|windsurf|gemini|copilot|agents|mcp'
find . -maxdepth 4 \( -name 'CLAUDE*.md' -o -name 'AGENTS*.md' -o -name 'GEMINI.md' \
  -o -name '.cursorrules' -o -name '.windsurfrules' -o -name '*.mdc' \
  -o -name 'copilot-instructions.md' -o -name '.mcp.json' -o -name 'mcp.json' \) \
  -not -path '*/node_modules/*' 2>/dev/null
ls ~/.claude ~/.cursor 2>/dev/null
```

Record each item with its scope (user or project) in a migration table before changing
anything. Importing never modifies or deletes the source tool's setup.

## Option A: built-in import

Codex CLI: start a local interactive session and run `/import`, then choose Claude Code
or Cursor and select setup, project files and recent chats. The ChatGPT desktop app has
the same flow under Settings > Import (it also lists Claude Cowork).

| Imported item | Lands in |
|---|---|
| Instruction files | `AGENTS.md` |
| `settings.json` | `config.toml` |
| Skills | Codex skills |
| Slash commands | Codex skills |
| MCP server configuration | Codex MCP configuration |
| Hooks | Codex hooks |
| Subagents | Codex subagents |
| Plugins | Codex plugins |
| Project memories (Claude Code) | Codex memories |
| Recent chats | Up to 50 chats from the last 30 days (CLI) |

`/import` is unavailable while a task is running, in remote sessions and while connected
to the local app-server daemon. After importing, still do the review steps below: the
docs call out tool restrictions in skills and agents, MCP auth, headers and env vars,
hook behaviour, and command templates that relied on arguments, shell interpolation or
file placeholders as needing manual checks.

## Option B: manual mapping

Use this when importing is unavailable, for tools `/import` does not cover, or to keep
the migration reviewable in one PR. Full per-tool details, including frontmatter and
syntax differences, are in [references/mapping.md](references/mapping.md); read it when
converting a specific file type.

| Source | Codex target |
|---|---|
| `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.github/copilot-instructions.md` | `AGENTS.md` at the same level |
| Nested instruction files in subdirectories | Nested `AGENTS.md` (closest file wins, appended last) |
| Personal, git-ignored instruction file | `~/.codex/AGENTS.md`, or a git-ignored `AGENTS.override.md` (it replaces that directory's `AGENTS.md`, so include the shared content) |
| User-level instructions (`~/.claude/CLAUDE.md` and similar) | `~/.codex/AGENTS.md` |
| Always-applied editor rules | Root or package `AGENTS.md` |
| Glob- or description-scoped editor rules | Nested `AGENTS.md` in matching directories, or a skill |
| Custom slash commands | Skills, explicit-only (`allow_implicit_invocation: false`) |
| Existing `SKILL.md` folders | `.agents/skills/<name>/` (same open skill format) |
| MCP JSON (`.mcp.json`, `.cursor/mcp.json`) | `[mcp_servers.<name>]` in `.codex/config.toml` or `codex mcp add` |
| Allow/deny permission lists | `sandbox_mode`, `approval_policy`, `.codex/rules/*.rules`, permission-profile `deny` |
| Lifecycle hooks | `.codex/hooks.json` or inline `[hooks]` |
| Subagent definitions | `.codex/agents/<name>.toml` with `name`, `description`, `developer_instructions` |

### Keeping two tools on one instruction file

During a transition, make `AGENTS.md` the source of truth and point the other tool at
it, or point Codex at the old file:

```toml
# ~/.codex/config.toml (bridge only; remove after migration)
project_doc_fallback_filenames = ["CLAUDE.md"]
```

Fallback names are read only when a directory has no `AGENTS.md`. A symlink
(`ln -s AGENTS.md CLAUDE.md`) also works if every tool on the team follows symlinks;
test it on Windows checkouts before relying on it.

## Workflow

```
- [ ] 1. Inventory and migration table
- [ ] 2. Instructions -> AGENTS.md (dedupe, trim, keep commands exact)
- [ ] 3. Commands and skills -> .agents/skills
- [ ] 4. MCP servers -> config.toml, then codex mcp list
- [ ] 5. Permissions -> sandbox, approvals, rules, profiles
- [ ] 6. Hooks and subagents
- [ ] 7. Verify behaviour, not just files
- [ ] 8. Decide what to retire and when
```

Step 2 rules: remove tool-specific phrasing ("use the Read tool", "in plan mode"),
keep build, test and lint commands verbatim, and stay under `project_doc_max_bytes`
(32 KiB by default for the whole chain). Codex has no include directive for
instruction files documented; inline what must always apply and link the rest as
"read docs/x.md before changing y".

Step 5: map "always allowed" shell commands to `prefix_rule(..., decision = "allow")`
only if they must run outside the sandbox; commands that work inside the
`workspace-write` sandbox need no rule. Map deny lists to `forbidden` rules plus
permission-profile `deny` paths for secret files.

## Verification

```bash
codex --ask-for-approval never "List the instruction files you loaded, in order."
codex -C services/payments --ask-for-approval never "Which instruction files apply here?"
codex mcp list
codex execpolicy check --pretty --rules .codex/rules/default.rules -- git push --force
```

Then, in an interactive session: `/skills` shows each migrated command; invoke two of
them with real arguments; `/mcp` lists the expected tools; `/debug-config` shows the
project layer loaded (the project must be trusted). Finally run one real task that the
old tool handled well and compare the diff.

## Gotchas

- Project `.codex/` config, hooks and rules load only for trusted projects; an
  untrusted checkout silently ignores them.
- Some source tools allow per-command tool restrictions inside commands or skills;
  Codex skills do not enforce those. Express hard limits as rules or sandbox settings.
- Command templates using shell-interpolation or file-inclusion syntax do not execute
  in skills; rewrite them as explicit steps ("run `git diff --stat` and use its output").
- Codex hook matchers accept `Bash` for shell commands and `Edit`/`Write` as aliases
  for `apply_patch`, and `mcp__<server>__<tool>` for MCP tools; matchers naming other
  tools (file reads, searches, web fetches) may never fire. Hosted tools such as web
  search do not run hooks. Trigger each hook once and confirm it (`/hooks` lists them).
- Imported chats are history, not live context; start new work in a fresh session.
- Do not delete the old tool's files until the team confirms the switch.

## Output template

```markdown
## Migration report
| Source item | Scope | Codex target | Method | Verified |
|---|---|---|---|---|
| CLAUDE.md | repo | AGENTS.md | manual, trimmed 9 KB -> 4 KB | instruction-list test |
| .claude/commands/release.md | repo | .agents/skills/release/ | /import, args rewritten | invoked with v2.4.0 |
| .mcp.json (github, sentry) | repo | .codex/config.toml | codex mcp add | /mcp shows 2 servers |
| settings.json deny rm -rf | user | ~/.codex/rules/default.rules | manual | execpolicy check |
Not migrated: <items and why>. Old files kept until: <date/decision>.
```
