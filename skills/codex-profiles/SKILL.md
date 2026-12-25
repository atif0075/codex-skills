---
name: codex-profiles
description: Creates and maintains Codex configuration profiles as separate ~/.codex/NAME.config.toml files selected with --profile, so one machine can switch between presets for model and reasoning effort, sandbox and approval policy, network access, MCP servers and CI runs. Includes a script that migrates legacy [profiles.NAME] tables, which Codex 0.134.0+ ignores. Use when a user wants quick versus deep modes, a locked-down profile for untrusted code, a CI profile for codex exec, or when --profile stopped working after an upgrade.
license: MIT
---

# Codex profiles

A good profile set is small (three to five presets), each file holds only the keys that
differ from the base config, every profile has a name that says when to use it, and each
one has been launched once to confirm the values actually take effect.

## How profiles work now

- A profile is a standalone file: `~/.codex/<name>.config.toml` (under `CODEX_HOME`).
  Names may contain letters, digits, `-` and `_`.
- Keys in the file are top-level, exactly like `config.toml`. Do not wrap them in
  `[profiles.<name>]`.
- Select with `--profile <name>` or `-p <name>`, for `codex`, `codex exec` and other
  commands that take shared options. There is no persistent "default profile" selector:
  the base `config.toml` IS the default.
- Precedence: CLI flags and `-c` > project `.codex/config.toml` > profile file > user
  `config.toml` > managed and system layers. A profile overrides your user defaults but
  NOT a trusted project's config or explicit flags.
- Since Codex 0.134.0, `[profiles.<name>]` tables in `config.toml` and the top-level
  `profile = "<name>"` key are no longer read.

"Config profiles" (this skill) are different from beta "permission profiles"
(`default_permissions` and `[permissions.<name>]`), which only define sandbox
filesystem and network rules. A config profile may select a permission profile.

## Workflow

```
- [ ] 1. Migrate legacy profile tables if present
- [ ] 2. Keep shared defaults in config.toml
- [ ] 3. Write one file per preset with only the differing keys
- [ ] 4. Launch each profile and confirm effective values
- [ ] 5. Document the set (name, purpose, command)
```

### 1. Migrate legacy tables

```bash
grep -nE '^\s*\[profiles\.|^\s*profile\s*=' "${CODEX_HOME:-$HOME/.codex}/config.toml"
python3 scripts/migrate_profiles.py                 # dry run: prints each new file
python3 scripts/migrate_profiles.py --write         # writes <name>.config.toml, keeps config.toml.bak
```

The script moves each `[profiles.<name>]` table (and nested `[profiles.<name>.x]`
tables, re-headed as `[x]`) into its own file with comments intact, removes the
top-level `profile = ...` selector, and refuses to overwrite existing profile files or
handle inline `[profiles]` definitions; migrate those by hand.

### 2. Base config holds the defaults

Put everything common in `~/.codex/config.toml` (model, everyday effort,
`approval_policy = "on-request"`, `sandbox_mode = "workspace-write"`, MCP servers). A
profile that repeats base values only creates drift.

### 3. A starter set

```toml
# ~/.codex/quick.config.toml  - small edits, renames, one-file fixes
model_reasoning_effort = "low"
model_verbosity = "low"
```

```toml
# ~/.codex/deep.config.toml  - design work, hard bugs, large refactors
model_reasoning_effort = "high"
plan_mode_reasoning_effort = "xhigh"
```

```toml
# ~/.codex/readonly.config.toml  - unfamiliar or untrusted code, audits
sandbox_mode = "read-only"
approval_policy = "on-request"
web_search = "disabled"

[shell_environment_policy]
inherit = "core"
ignore_default_excludes = false
```

```toml
# ~/.codex/deps.config.toml  - dependency upgrades that need registries
[sandbox_workspace_write]
network_access = true

[features.network_proxy]
enabled = true
domains = { "registry.npmjs.org" = "allow", "pypi.org" = "allow", "files.pythonhosted.org" = "allow" }
```

```toml
# ~/.codex/ci.config.toml  - used as codex exec --profile ci in pipelines
approval_policy = "never"
sandbox_mode = "workspace-write"
model_reasoning_summary = "none"

[history]
persistence = "none"
```

Effort levels available depend on the model (`low`, `medium`, `high`, `xhigh`, `max`,
`ultra` are the documented names). Check what the current model offers with `/model`
before writing a level into a profile; levels are not portable across models.

Use a profile, not a `-c` flag, when the same override is typed more than twice a week.
For a single run, use a dedicated flag. `-c` is deprecated since 0.175 and accepts only older
config keys, so a profile is also the place for newer settings.

### 4. Confirm each profile

```bash
codex --profile deep            # then /status: model, effort, approval policy, sandbox
codex --profile readonly        # then /debug-config: profile layer listed above the user layer
codex exec --profile ci --strict-config --ephemeral "Reply with OK"
```

If a profile value does not show up, the usual cause is a trusted project
`.codex/config.toml` or a flag setting the same key with higher precedence.

### 5. Document the set

Add a short table to your personal notes or the team's onboarding doc:

```markdown
| Profile | Use for | Command |
|---|---|---|
| (none) | everyday work | `codex` |
| quick | one-file fixes | `codex -p quick` |
| deep | design and hard bugs | `codex -p deep` |
| readonly | unfamiliar repos | `codex -p readonly` |
| ci | pipelines | `codex exec -p ci "..."` |
```

## Gotchas

- Project config outranks profiles. A repo that pins `model` in `.codex/config.toml`
  wins over `--profile`; use `-m` on the command line for that one run.
- Profile selection keys (`profile`, `profiles`) are ignored inside project config files.
- `codex features enable/disable` always edits `config.toml`; the `features` command does
  not accept `--profile`. Put feature toggles for a profile under `[features]` in its file.
- `sandbox_mode` in a profile disables permission profiles for that run, because the two
  models do not compose.
- The Codex GitHub Action rejects `codex-args` that select alternate config profiles in
  protected runs; configure CI through action inputs or a trusted `codex-home` instead.
- Profiles can set `model_catalog_json`; the profile's value wins over the base file.
- Do not store secrets in profile files. Reference environment variables
  (`bearer_token_env_var`, `env_key`) instead.

## Output contract

```markdown
**Profiles:** quick, deep, readonly, deps, ci (files in ~/.codex/)
**Migrated:** [profiles.deep], [profiles.ci] from config.toml (backup config.toml.bak)
**Verified:** each launched; /status shows expected effort and sandbox; ci passes --strict-config
**Precedence notes:** repo X pins model in .codex/config.toml, profile model ignored there
```
