---
name: agents-md-monorepo
description: Designs a layered set of nested AGENTS.md and AGENTS.override.md files for monorepos and multi-service repositories, so Codex gets repo-wide rules from the root and package-specific commands from the directory it works in, without duplicated or contradictory guidance or blowing the project_doc_max_bytes budget. Use when a monorepo has packages with different toolchains, when Codex applies root rules inside a package that needs other commands, or when debugging which AGENTS.md files Codex actually loaded.
license: MIT
---

# AGENTS.md in monorepos

Done well, each directory Codex is started from yields a short, correct chain: universal
rules once at the root, then only the deltas that matter for that package, with the exact
commands that work there. Nothing is repeated, nothing contradicts, and the whole chain
fits the byte budget.

## Discovery rules you are designing for

| Rule | Consequence for layout |
|---|---|
| Codex walks from the project root (first ancestor with `.git`, or `project_root_markers`) down to the working directory | Rules in sibling packages never load; rules in ancestors always load |
| One file per directory: first non-empty of `AGENTS.override.md`, `AGENTS.md`, then `project_doc_fallback_filenames` | An override in a directory hides that directory's `AGENTS.md` completely |
| Files are concatenated root first | Deeper files come later and win when they conflict |
| Combined size capped by `project_doc_max_bytes` (32 KiB default) | Text past the cap is dropped, and deeper (more specific) files are the ones lost |
| Chain is built once per run, from the starting directory | Starting Codex at the repo root means package files are NOT loaded, even when it edits that package |
| Global `~/.codex/AGENTS.md` (or `AGENTS.override.md`) loads first | Personal preferences can leak into team runs; keep them minimal |

The fourth row is the important trap: because truncation removes the tail, a bloated root
file starves the package files that carry the most specific instructions.

The fifth row is the second trap. When a task spans packages or Codex is launched
at the root, the root file must tell Codex where package rules live, for example: "Before
editing under `packages/<name>/`, read `packages/<name>/AGENTS.md`."

## Workflow

```
- [ ] 1. Map packages, toolchains and where people start Codex
- [ ] 2. Print the current chain for each starting directory
- [ ] 3. Decide what lives at root vs package level
- [ ] 4. Write or refactor the files
- [ ] 5. Re-run the chain check and a live load check
```

### 1. Map the repository

```bash
cat pnpm-workspace.yaml turbo.json nx.json lerna.json go.work Cargo.toml 2>/dev/null | head -80
git ls-files | grep -E '(^|/)(package.json|pyproject.toml|go.mod|Cargo.toml|pom.xml|build.gradle(.kts)?)$' | head -50
git ls-files | grep -E '(^|/)AGENTS(\.override)?\.md$'
cat .codex/config.toml 2>/dev/null    # project_doc_* and project_root_markers can be set per project (trusted projects only)
```

Ask or infer where sessions start: repo root (common in the desktop app and CI), or
inside a package (common for CLI users). Design for both.

### 2. Print the effective chain

Use the bundled script, which applies the documented lookup order, flags shadowed files and
reports cumulative bytes:

```bash
python3 scripts/agents_chain.py packages/billing            # chain for one starting dir
python3 scripts/agents_chain.py . --audit                    # every instruction file and what it shadows
python3 scripts/agents_chain.py apps/web --fallback TEAM_GUIDE.md --max-bytes 65536
```

It exits 1 when the project files exceed the budget. Pass `--fallback` for each name in
`project_doc_fallback_filenames` and `--max-bytes` when the limit is raised.

### 3. Decide placement

| Content | Place it in |
|---|---|
| Package manager, workspace-wide install, commit and PR rules, security boundaries | Root `AGENTS.md` |
| Map of packages and a pointer to package files | Root `AGENTS.md` (a 5 to 15 line table) |
| How to run one package's tests, lint, build | That package's `AGENTS.md` |
| Toolchain that differs from the root (Go service in a TS monorepo) | Package `AGENTS.md`, stating the commands in full |
| A rule that must REPLACE the parent's rule for a subtree | State the replacement explicitly in the package file ("In this package use `make test`, not `pnpm test`") |
| Temporary instructions during a migration or incident | `AGENTS.override.md` in the affected directory, with an owner and removal date inside it |
| Code review rules for one service | `## Code Review Rules` section in that service's `AGENTS.md` |

Prefer plain `AGENTS.md` files that add to their parents. Use `AGENTS.override.md` only
when a directory's normal file must be suppressed; it does not suppress ancestor files.
To neutralise an ancestor rule, the deeper file has to contradict it in words, and the
later position makes it win.

### 4. Write the files

Root file pattern:

```markdown
# AGENTS.md (repo root)

## Workspace
- pnpm workspaces + Turborepo. Install: `pnpm install --frozen-lockfile`.
- Run a task for one package: `pnpm turbo run test --filter=@acme/billing`.
- Full CI check: `pnpm turbo run lint typecheck test`.

## Packages
| Path | Stack | Instructions |
|---|---|---|
| `apps/web` | Next.js | `apps/web/AGENTS.md` |
| `services/billing` | Go 1.23 | `services/billing/AGENTS.md` |
| `packages/ui` | React library | inherits root rules only |

Before changing files under a path listed above, read its AGENTS.md if you did not
start in that directory.

## Boundaries
- Never edit another package's generated code; regenerate it.
- Cross-package changes: update the consumer and the provider in the same change.
```

Package file pattern (keep it to the deltas):

```markdown
# services/billing/AGENTS.md

This package is Go, not TypeScript. Root pnpm commands do not apply here.

## Commands
- Test: `go test ./...`  (one test: `go test ./internal/invoice -run TestRounding`)
- Lint: `golangci-lint run`
- Regenerate mocks: `go generate ./...`

## Rules
- Amounts are `int64` cents. Never use float64 for money.
- Migrations live in `migrations/`; never edit a merged migration.
```

### 5. Verify

1. `python3 scripts/agents_chain.py <dir>` for the root and every package with its own
   file: right files listed, no unexpected `ignored:` lines, total under budget.
2. Live check from a package directory, without a model call:
   ```bash
   cd services/billing && codex debug prompt-input > /tmp/pi.json && grep -c "This package is Go" /tmp/pi.json
   ```
3. Behavioral check:
   ```bash
   codex exec --cd services/billing --ephemeral "Which test command applies here? Quote your instructions."
   ```
   If the quoted rules come from the wrong file, look for a stray `AGENTS.override.md`
   (in the repo or `~/.codex/`) or a `CODEX_HOME` pointing elsewhere.

## Gotchas

- Codex launched at the repo root does not auto-load `packages/x/AGENTS.md` when it later
  edits `packages/x`. The root pointer table is what makes the agent go read it.
- A nested git repository or submodule with its own `.git` becomes its own project root;
  ancestors above it stop loading. Set `project_root_markers` if that is wrong.
- `project_root_markers = []` makes the working directory the root, so only that one
  directory's file (plus global) loads.
- Raising `project_doc_max_bytes` is a fix of last resort: every byte is spent on every
  turn. Shorten the root first.
- Untrusted projects skip project `.codex/config.toml`, so fallback names or byte limits
  set there are ignored until the project is trusted. Put them in `~/.codex/config.toml`
  when they must always apply.
- Overrides left behind after an incident keep hiding the real file. Grep for
  `AGENTS.override.md` in reviews and give each one an expiry line.

## Output contract

```markdown
**Chain check:** root (2.1 KB) -> services/billing (0.9 KB) = 3.0 KB of 32 KB
**Files changed:** AGENTS.md (cut from 410 to 120 lines), services/billing/AGENTS.md (new)
**Overrides:** none | services/x/AGENTS.override.md (owner, expiry)
**Verified:** prompt-input contains package rules from services/billing and apps/web
```
