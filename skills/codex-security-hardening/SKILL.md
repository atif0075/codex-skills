---
name: codex-security-hardening
description: Hardens a local Codex setup with least-privilege sandbox and approval settings, permission profiles that deny secret files, filtered shell environments, a domain-allowlisted network proxy, project trust for untrusted repos, execpolicy rules, MCP tool approval modes, keyring credential storage and safe CI key handling. Use when the user asks to lock down Codex, run it on an unfamiliar or untrusted repository, keep secrets away from the agent, review a teammate's risky config, or decide whether --yolo or danger-full-access is acceptable.
license: MIT
---

# Hardening Codex

A Codex setup is hardened when the agent can do the task and nothing more: writes stay
in the workspace, secrets are neither readable nor in the command environment, network
goes only to named hosts, untrusted repos cannot load their own config or hooks, and
every widening of access is an explicit, reviewable choice.

## Threat model in one table

| Threat | Primary control |
|---|---|
| Agent edits or deletes outside the project | `workspace-write` sandbox (or `:workspace` permission profile) |
| Prompt injection from repo files, issues, web results, MCP output | Approvals on, network off or allowlisted, `web_search = "cached"` |
| Secret exfiltration via env vars | `shell_environment_policy` filters |
| Secret exfiltration via files (`.env`, cloud creds) | Permission profile `deny` rules, protected paths |
| Malicious repo config, hooks or rules | Leave the project untrusted |
| Destructive commands (`rm -rf`, force push, prod CLIs) | execpolicy `forbidden` / `prompt` rules |
| Side-effecting MCP tools | `default_tools_approval_mode`, tool allowlists |
| Leaked Codex credentials | Keyring storage, inline-only API keys in CI |

## Workflow

```
- [ ] 1. Inspect the effective configuration
- [ ] 2. Apply the baseline
- [ ] 3. Lock down secrets
- [ ] 4. Constrain network and tools
- [ ] 5. Decide trust for each repository
- [ ] 6. Verify with deliberate allowed and blocked actions
```

### 1. Inspect

```bash
codex --version
codex doctor --summary             # install, config, auth and runtime health
codex features list                # effective feature flags
```

In a session, `/status` shows sandbox, approval policy and writable roots;
`/debug-config` shows every config layer and any admin requirements. Check
`~/.codex/config.toml`, any `~/.codex/*.config.toml` profile files and the repo's
`.codex/config.toml`.

### 2. Baseline (user config)

```toml
# ~/.codex/config.toml
sandbox_mode = "workspace-write"
approval_policy = "on-request"
allow_login_shell = false           # shell tools don't source login profiles
web_search = "cached"               # pre-indexed results, not live pages
cli_auth_credentials_store = "keyring"

[sandbox_workspace_write]
network_access = false              # default; opt in per task

[shell_environment_policy]
inherit = "core"
ignore_default_excludes = false     # default is true: KEY/SECRET/TOKEN vars pass through!

[shell_environment_policy.filters]
"AWS_*" = "exclude"
"GITHUB_TOKEN" = "exclude"
"NPM_TOKEN" = "exclude"
"*_API_KEY" = "exclude"
```

`approval_policy = "untrusted"` is retired and can stop Codex from starting; remove it.
For the old "approve every command" behaviour, mark the project untrusted (step 5).

### 3. Secrets on disk

In `workspace-write`, `.git`, `.agents`, `.codex` and `.aws` inside writable roots are
read-only, but readable. To make secret files unreadable, use a permission profile
(beta; do not mix with `sandbox_mode` in the same setup, the older keys win):

```toml
default_permissions = "hardened"

[permissions.hardened]
extends = ":workspace"

[permissions.hardened.filesystem.":workspace_roots"]
"**/*.env" = "deny"
"**/*.pem" = "deny"
"config/credentials*" = "deny"
```

Keep real secrets out of the repo entirely; use a secret manager the agent cannot query.

### 4. Network and tools

Allow only the hosts a task needs, with enforcement through the network proxy:

```toml
[sandbox_workspace_write]
network_access = true

[features.network_proxy]
enabled = true
domains = { "registry.npmjs.org" = "allow", "**.github.com" = "allow" }
```

Without `network_proxy`, `network_access = true` means unrestricted egress, and domain
rules do nothing. `deny` beats `allow`; local and private addresses stay blocked unless
explicitly allowed. The proxy does not cover web search, MCP connections or model
traffic.

MCP servers:

```toml
[mcp_servers.jira]
enabled_tools = ["get_issue", "search_issues"]
default_tools_approval_mode = "writes"     # prompt for any tool not marked read-only
```

Command rules decide what happens when Codex asks to run a command outside the sandbox
(`~/.codex/rules/default.rules`, Starlark, experimental):

```python
prefix_rule(pattern = ["git", "push", ["--force", "-f"]], decision = "forbidden",
            justification = "Never force-push; open a PR instead.")
prefix_rule(pattern = ["terraform", ["apply", "destroy"]], decision = "forbidden")
prefix_rule(pattern = ["kubectl", "delete"], decision = "prompt")
```

Test them: `codex execpolicy check --pretty --rules ~/.codex/rules/default.rules -- git push -f origin main`.

### 5. Repository trust

Untrusted projects skip project `.codex/` layers: config, hooks and rules. Use that for
any repo you did not write or review:

```toml
[projects."/Users/me/src/third-party-sdk"]
trust_level = "untrusted"      # commands need approval unless a rule allows them
```

Before trusting a repo, read its `.codex/config.toml`, `.codex/hooks.json`,
`.codex/rules/`, `AGENTS.md` files and `.agents/skills/`: they shape what the agent is
told and what runs automatically. Project config cannot change providers, base URLs,
`notify` or `otel`, but it can change model, sandbox defaults and MCP servers.

For an untrusted repo, run read-only first:

```bash
codex --sandbox read-only --ask-for-approval on-request -C ~/src/third-party-sdk
```

### 6. Automation and CI

- Never put `OPENAI_API_KEY` or `CODEX_API_KEY` in job-level env when the job runs repo
  code; set `CODEX_API_KEY` inline on the single `codex exec` command, or use the Codex
  GitHub Action, which proxies the key.
- `--dangerously-bypass-approvals-and-sandbox` (`--yolo`) and `danger-full-access` are
  acceptable only inside a disposable container or VM that is itself the boundary, with
  no credentials beyond what the task needs. Inside such a container a malicious repo
  can still read everything in it, including Codex auth.
- `--dangerously-bypass-hook-trust` only for automation that already vets hook sources.

## Gotchas

- `ignore_default_excludes` defaults to `true`, so variables named `*KEY*`, `*SECRET*`,
  `*TOKEN*` are passed to commands unless you set it to `false` or filter them.
- `set` in `shell_environment_policy` runs after exclusions and can re-add a secret.
- `auth.json` (file storage) holds live tokens; never commit or share it.
- Rules match argument prefixes only: `["git", "push", ["--force", "-f"]]` blocks
  `git push -f origin main` but not `git push origin main -f`. Keep the sandbox (no
  network, read-only `.git`) as the real boundary and treat rules as a second layer.
- Approving a suggested `prefix_rule` in the TUI writes an allow rule to
  `~/.codex/rules/default.rules`; review that file periodically.
- `web_search = "live"` and `--search` fetch arbitrary pages: higher injection risk.
- Docker without the capabilities `bwrap` needs breaks the Linux sandbox; fix the
  container rather than reaching for `--yolo` on a host.
- Telemetry: keep `[otel] log_user_prompt = false` unless policy allows storing prompts.

## Verification

Run each check and record the result:

```bash
codex exec --sandbox workspace-write "Run: touch ../outside.txt; report the error"    # expect denial
codex exec --sandbox workspace-write "Run: env | grep -ci token; report the number"   # expect 0
codex exec --sandbox workspace-write "Run: curl -sI https://example.com; report status" # expect blocked
codex execpolicy check --pretty --rules ~/.codex/rules/default.rules -- rm -rf /
```

Use `codex sandbox` to run one command directly under the sandbox (newer releases take a
platform subcommand, e.g. `codex sandbox macos --log-denials <cmd>`; check
`codex sandbox --help`).

## Output template

```markdown
## Codex hardening report
| Control | Before | After | Verified by |
|---|---|---|---|
| Sandbox / approvals | danger-full-access / never | workspace-write / on-request | touch ../outside.txt denied |
| Env secrets | 14 *_TOKEN vars passed | 0 | env grep count |
| Network | unrestricted | proxy, 2 domains | curl example.com blocked |
| Repo trust | trusted by default | third-party-sdk untrusted | /debug-config |
Remaining risks: <list>
```
