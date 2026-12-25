---
name: codex-mcp-servers
description: Adds, scopes and debugs MCP servers for Codex with codex mcp add and [mcp_servers.NAME] tables in config.toml, covering stdio and streamable HTTP transports, env and env_vars forwarding, bearer tokens and OAuth login, enabled_tools and disabled_tools, per-tool approval modes, timeouts, required servers and plugin-provided servers. Use when a user wants to connect Codex to an MCP server such as GitHub, Sentry, Figma, Playwright or internal tools, when an MCP server does not appear in /mcp, times out or fails auth, or when tool output floods the context.
license: MIT
---

# MCP servers in Codex

A server is set up well when it starts within its timeout on every machine that uses the
config, exposes only the tools the work needs, asks for approval on anything that writes,
keeps secrets in environment variables or the OAuth store rather than in TOML, and shows
up in `/mcp` with its tools listed.

## Where the config lives

- User: `~/.codex/config.toml` (what `codex mcp add` writes).
- Project: `.codex/config.toml`, loaded only when the project is trusted. Good for
  servers the whole team needs; never put secrets there.
- Plugins can bundle servers; their launch command comes from the plugin, but you can
  still set policy under `[plugins."<plugin>@<marketplace>".mcp_servers.<server>]`.
- The CLI, IDE extension and desktop app share this configuration.

## Workflow

```
- [ ] 1. Confirm the server runs on its own
- [ ] 2. Add it (CLI for simple cases, TOML for control)
- [ ] 3. Wire credentials through env vars or OAuth
- [ ] 4. Restrict tools and set approval modes
- [ ] 5. Verify in /mcp and with one real call
```

### 1. Run it standalone first

```bash
npx -y @playwright/mcp@latest --help          # stdio: does the command even start?
curl -sI https://mcp.example.com/mcp          # HTTP: reachable from this machine?
npx @modelcontextprotocol/inspector npx -y @playwright/mcp@latest   # list and call tools interactively
```

If it fails here, Codex cannot fix it. Note the runtime it needs (node, uv, docker) and
whether that binary is on the PATH Codex sees.

### 2. Add it

CLI:

```bash
codex mcp add context7 -- npx -y @upstash/context7-mcp
codex mcp add internal-api --env API_BASE=https://api.internal.example -- uv run --directory /opt/tools/api-mcp server.py
codex mcp add sentry --url https://mcp.sentry.dev/mcp
codex mcp add example --url https://mcp.example.com --bearer-token-env-var EXAMPLE_TOKEN
codex mcp list            # add --json for scripts
codex mcp get sentry --json
codex mcp remove context7
```

TOML for full control:

```toml
[mcp_servers.tracker]
url = "https://mcp.tracker.example.com/mcp"
bearer_token_env_var = "TRACKER_TOKEN"         # value read from the environment at startup
enabled_tools = ["get_ticket", "search_tickets", "add_comment"]   # exact names from /mcp verbose
default_tools_approval_mode = "writes"          # prompt for tools not marked read-only
startup_timeout_sec = 20
tool_timeout_sec = 90

[mcp_servers.tracker.tools.add_comment]
approval_mode = "prompt"

[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp@latest"]
env_vars = ["PLAYWRIGHT_BROWSERS_PATH"]          # forward selected variables from Codex's env
tool_timeout_sec = 120
required = false

[mcp_servers.playwright.tools.browser_snapshot]
output_token_limit = 8000                        # cap one noisy tool's output

[mcp_servers.legacy-tool]
command = "/opt/tools/legacy-mcp"
enabled = false                                  # keep config, do not start
```

Key reference:

| Key | Transport | Meaning |
|---|---|---|
| `command`, `args`, `cwd` | stdio | How to launch the process |
| `env` | stdio | Fixed variables set for the server |
| `env_vars` | stdio | Names of variables to forward from Codex's environment |
| `url` | HTTP | Streamable HTTP endpoint |
| `bearer_token_env_var` | HTTP | Env var holding a bearer token |
| `http_headers`, `env_http_headers` | HTTP | Static headers; headers from env vars |
| `http_headers_helper` | HTTP | Local command printing a JSON object of headers (short-lived tokens) |
| `auth = "oauth"` (default) | HTTP | Use stored OAuth credentials from `codex mcp login` |
| `scopes`, `oauth_resource`, `[mcp_servers.x.oauth]` | HTTP | OAuth scopes, resource, pre-registered client |
| `enabled_tools`, `disabled_tools` | both | Allow list, then deny list |
| `default_tools_approval_mode`, `tools.<t>.approval_mode` | both | `auto`, `prompt`, `writes`, `approve` |
| `tools.<t>.output_token_limit` | both | Per-tool output budget |
| `startup_timeout_sec` (default 10), `tool_timeout_sec` (default 60) | both | Timeouts |
| `required` | both | Fail startup (and `codex exec`) if this server cannot initialize |
| `enabled` | both | Off without deleting |

### 3. Credentials

- Token-based HTTP: `bearer_token_env_var` and export the variable in the shell or
  launcher that starts Codex. The token never lands in the file.
- OAuth: `codex mcp login <name>` (add `--scopes a,b` to override scopes). In the TUI,
  `/mcp login <name>`. Pre-registered clients: `codex mcp add NAME --url URL
  --oauth-client-id ID [--oauth-client-secret "$SECRET"]`, then register the exact
  callback URL Codex prints. The secret is saved into `config.toml`, so keep that file
  private.
- `codex mcp logout <name>` clears stored OAuth credentials.

### 4. Restrict tools

Large servers expose dozens of tools; each tool definition costs context on every turn
and widens what a prompt injection can reach. Allow-list the tools the workflow uses,
set `default_tools_approval_mode = "writes"` or `"prompt"` for anything that changes
external state, and reserve `"approve"` (auto-approve) for read-only tools you trust.
Codex always prompts for tools annotated as destructive unless they also claim read-only.

### 5. Verify

1. Restart Codex (config is read at startup), run `/mcp` and `/mcp verbose`: the server
   is listed, connected, with the expected tools.
2. Ask for one harmless call: "Use the tracker MCP server to fetch ticket 1 and print its title."
3. For CI, set `required = true` on servers the job needs and run
   `codex exec --json "..."`; a server that cannot start now fails the run.

## Debugging table

| Symptom | Likely cause | Fix |
|---|---|---|
| Not listed in `/mcp` | Typo in table name, project not trusted, `enabled = false` | `codex mcp list`; `/debug-config` |
| "startup timed out" | Slow `npx` download or cold start | Raise `startup_timeout_sec`; preinstall the package; pin a version |
| `command not found` | Codex was launched with a minimal PATH (IDE, desktop app, CI) | Use an absolute path to the binary |
| Auth errors on stdio server | Token in your shell not forwarded | Add the name to `env_vars` or set it under `env` |
| 401/403 on HTTP | Token var unset, wrong scopes | `echo $VAR`; `codex mcp login NAME --scopes ...` |
| OAuth redirect fails | Callback not registered exactly | Register the URL `codex mcp add` printed; set `mcp_oauth_callback_port` if a fixed port is required |
| Tools listed but never used | Vague tool descriptions or too many tools | Mention the server by name in the prompt; trim `enabled_tools` |
| Context fills with tool output | Large snapshots, logs, pages | `tools.<t>.output_token_limit`; ask for narrower queries |
| stdio server crashes on start | Server prints logs to stdout | Server must log to stderr; fix the server |
| Codex starts before optional servers | Grace period | `mcp_optional_startup_grace_ms` (default 1000; 0 waits for each startup timeout) |

Set `log_dir` (or run `codex -c log_dir=./.codex-log`) to get `codex-tui.log` with
server startup errors.

## Gotchas

- MCP traffic is not filtered by the sandbox network proxy. A server with network access
  is its own egress path; restrict it at the server or with tool allow lists.
- Prefer pinned versions (`@playwright/mcp@0.0.x`) over `@latest` for team configs.
- `codex mcp-server` (running Codex itself as an MCP server) was removed; use
  `codex app-server` for embedding Codex.
- MCP elicitation requests are auto-cancelled in `codex exec`.
- Never paste tokens into `http_headers` in a committed project config.
- Building or changing the server itself is a different job: use `mcp-server-builder`.

## Output contract

```markdown
**Added:** tracker (HTTP, bearer via TRACKER_TOKEN), playwright (stdio, npx pinned)
**Scope:** user config | project .codex/config.toml (trusted)
**Tools exposed:** tracker 3 of 40 (writes prompt), playwright all (snapshot capped at 8k tokens)
**Verified:** /mcp shows both connected; tracker get_ticket call returned ticket 1
```
