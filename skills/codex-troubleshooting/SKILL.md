---
name: codex-troubleshooting
description: Diagnoses and fixes Codex CLI, IDE and app problems with a fixed triage order (codex doctor, codex login status, /status, /debug-config, --strict-config, RUST_LOG and log_dir logs) covering start-up and config errors, retired settings, sign-in and TLS failures, unknown models, sandbox denials, MCP servers that time out or show no tools, missing skills, AGENTS.md or hooks, and slow or stuck runs. Use when Codex errors, refuses to start, cannot authenticate, keeps getting denied, an MCP server fails, or a run hangs or crawls.
license: MIT
---

# Troubleshooting Codex

A Codex problem is fixed when the root cause is named (config layer, auth, sandbox,
network, server, version), the change that fixed it is minimal and recorded, and the
original failing action now succeeds. Widening permissions until the error disappears is
not a fix.

## Triage order

Run these before changing anything; most issues show up in the first three.

```bash
codex --version                       # many fixes depend on version; compare with docs
codex doctor --summary                # install, config, auth, MCP, sandbox, connectivity
codex doctor                          # details for any warn/fail rows (--json for a redacted report)
codex login status                    # which auth method is active
codex exec --strict-config "say ok"   # fails with file:line on config keys this version does not know
```

Inside a session:

| Command | Shows |
|---|---|
| `/status` | Model, approval policy, writable roots, context and limit usage |
| `/debug-config` | Config layers in order, on/off state, requirements and their sources |
| `/mcp verbose` | MCP servers, status and tools |
| `/hooks` | Hooks, trust state |
| `/warnings` | Warnings shown earlier in the session |
| `/ps` | Background terminals and recent output |

Logs:

```bash
RUST_LOG=debug codex -c log_dir=./.codex-log      # plaintext TUI log
tail -F ./.codex-log/codex-tui.log
RUST_LOG=info codex exec "..."                    # exec logs inline (default level is error)
```

`codex login` writes `codex-login.log` in the log directory. Desktop app logs on macOS:
`~/Library/Logs/com.openai.codex/YYYY/MM/DD`. Session transcripts:
`~/.codex/sessions/`. Review logs for secrets before sharing them.

## Symptom map

| Symptom | First suspect | Fix |
|---|---|---|
| Codex will not start after an update | Retired setting such as `approval_policy = "untrusted"` | Remove it; use `[projects."<path>"] trust_level = "untrusted"` for strict approvals |
| `--profile x` ignores settings | Profile still in `[profiles.x]` in config.toml (unsupported since 0.134.0) | Move to `~/.codex/x.config.toml` with top-level keys; delete `profile = ...` selector |
| Setting has no effect | Overridden by a higher layer, or project untrusted | `/debug-config`; check CLI flags, project `.codex/config.toml`, requirements |
| Startup warning about ignored project keys | Provider, base URL, notify, otel or profile keys in project config | Move them to `~/.codex/config.toml` |
| Unknown or unavailable model | Retired id or not on your plan | `/model` or `codex debug models`; replace the id everywhere |
| Custom provider rejected | `wire_api = "chat"` or Chat Completions-only endpoint | Use a Responses API-compatible endpoint |
| Browser login cannot complete on a server | No local browser | `codex login --device-auth`, or `ssh -L 1455:localhost:1455`, or copy `auth.json` |
| TLS or certificate errors behind a proxy | Corporate TLS interception | `export CODEX_CA_CERTIFICATE=/path/corp-root.pem` |
| Keyring errors at login | No OS credential store (containers, minimal Linux) | `cli_auth_credentials_store = "file"` (protect `auth.json`) or `"auto"` |
| Billed to API instead of plan | `CODEX_API_KEY` or API-key login active | `codex login status`; unset the variable |
| Command denied: write outside workspace | Sandbox boundary | Add the path with `--add-dir`, or do it yourself; do not jump to full access |
| `git commit` needs approval | `.git` is read-only in workspace-write | Expected; approve, or commit yourself |
| `npm install`/`curl` fails offline | Network off by default | `-c sandbox_workspace_write.network_access=true` for that run, ideally with the network proxy allowlist |
| Linux sandbox errors in Docker | Container blocks namespaces, setuid `bwrap` or seccomp | Grant the capabilities, or make the container the boundary and use `--sandbox danger-full-access` inside it |
| MCP server "timed out" at start | Cold `npx`/`uvx` download over 10 s default | `startup_timeout_sec = 60`; pre-install the package |
| MCP tool calls time out | Slow tool over 60 s default | `tool_timeout_sec` for that server |
| MCP server starts but shows no tools | `enabled_tools`/`disabled_tools` filter, crash on init, or logs written to stdout | `/mcp verbose`; run the server command by hand; servers must log to stderr |
| MCP server missing its token | Env not forwarded to stdio servers | `env_vars = ["TOKEN_NAME"]` or `env = { ... }` |
| `codex exec` exits on MCP failure | Server marked `required = true` | Fix the server, or drop `required` for optional ones |
| Skill not offered | Wrong location, `name` mismatch, disabled in `[[skills.config]]`, catalog budget warning | Check `.agents/skills/<name>/SKILL.md`; restart Codex |
| AGENTS.md rules ignored | Different `CODEX_HOME`, empty file, an `AGENTS.override.md` shadowing it, size cap | Ask Codex to list loaded instruction files; check `project_doc_max_bytes` |
| Hooks never fire | Not trusted yet, project untrusted, matcher uses a tool name Codex does not emit | `/hooks` to trust; matchers `Bash`, `apply_patch` or `Edit|Write`, `mcp__server__tool` |
| Run looks frozen | Waiting for an approval, or a long background command | Check the approval prompt; `/ps`, `/stop` |
| Runs are slow | High effort, huge context, many MCP servers, slow tests in loop | Lower effort, trim context, scope tests; `/fast` if available and worth the usage |
| Works in CLI, not in the desktop app | Different bundled Codex versions | Compare `codex --version` with the app's bundled binary version |

For detailed steps per category (config layers, auth, sandbox, MCP, performance), read
[references/symptoms.md](references/symptoms.md) when the table's fix does not resolve
the issue.

## Workflow

```
- [ ] 1. Capture the exact error text, command, and codex --version
- [ ] 2. Run the triage commands; note any warn/fail rows
- [ ] 3. Classify: config | auth | model | sandbox | network | MCP | discovery | performance
- [ ] 4. Reproduce minimally (codex exec with one prompt, or the raw command under codex sandbox)
- [ ] 5. Apply the narrowest fix at the right layer
- [ ] 6. Re-run the original action and the triage command that flagged it
- [ ] 7. Record cause and fix
```

Minimal reproduction helpers:

```bash
codex exec --ignore-user-config --sandbox read-only "say hi"   # is user config the cause?
codex exec -c mcp_servers.github.enabled=false "say hi"         # is one MCP server the cause?
codex mcp list                                                 # configured servers
codex features list                                            # effective feature flags
```

## Hard rules

- Never fix a sandbox denial by switching to `danger-full-access` or `--yolo` on a host
  machine. Grant the specific path or network access the task needs.
- Never paste `auth.json`, tokens or full session logs into issues or chats.
- Change one thing at a time and re-run the failing action after each change.
- When docs and `codex --help` disagree, trust the installed version's `--help`, and
  consider `codex update`.

## Escalate

If still broken: `/feedback` in the session (attach the session if appropriate and keep
the returned session id), and search or open an issue at github.com/openai/codex/issues
with version, OS, the doctor summary and the minimal reproduction.

## Output template

```markdown
**Symptom:** `codex exec` exits with "MCP server sentry failed to start".
**Version / OS:** codex-cli 0.165.0, Ubuntu 24.04 (CI runner)
**Cause:** Server marked `required = true`; `npx` cold download took 18 s > 10 s default.
**Fix:** `startup_timeout_sec = 45` and pre-install step in CI (project .codex/config.toml).
**Verified:** codex doctor mcp row ok; original job green twice.
```
