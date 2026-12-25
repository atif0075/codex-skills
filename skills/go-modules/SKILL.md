---
name: go-modules
description: Manages Go modules end to end - go.mod and go.sum hygiene, go get upgrades and downgrades, major-version /v2 paths, replace and retract directives, go.work multi-module workspaces, tool dependencies, and private modules via GOPRIVATE, GOPROXY and git auth. Use when go build fails with missing go.sum entries or ambiguous imports, when bumping or pinning a dependency, releasing a v2, wiring a monorepo with go.work, or fetching modules from a private GitHub or GitLab org.
license: MIT
---

# Go modules

Done well means: `go mod tidy -diff` prints nothing, `go build ./...` and `go test ./...`
pass with `GOFLAGS=-mod=readonly`, every version in go.mod is a tagged release or a
deliberate pseudo-version, and nothing in go.mod points at a path on someone's laptop.

## Before changing anything

```bash
cat go.mod; ls go.work go.work.sum 2>/dev/null   # workspace mode changes resolution
go env GOVERSION GOTOOLCHAIN GOPROXY GOPRIVATE GOFLAGS GOWORK
go list -m                                       # main module(s)
git tag --list 'v*' --sort=-v:refname | head     # released versions, if this is a library
```

Read `AGENTS.md` for the project's Go version policy and release process. Module downloads
need network; in a Codex sandbox with network off, `go build` can still work from the
module cache (`go env GOMODCACHE`) or a `vendor/` directory, so check those before asking
for approval. Never set `GOSUMDB=off` or `GOINSECURE` just to get past a checksum or TLS
failure; find the cause.

## How resolution works (the part people get wrong)

- Go uses minimal version selection: the build gets the **highest version any requirement
  asks for**, not the newest available. Upgrading one dependency can raise others.
- The `go` line is a minimum language and toolchain version (Go 1.21+). If the local
  toolchain is older, `GOTOOLCHAIN=auto` downloads a newer one (network). The optional
  `toolchain` line is only a preference for the main module.
- `replace` and `exclude` apply only in the main module. A library's replaces are ignored
  by everyone who imports it. Never ship a library that only builds because of a replace.
- `go.sum` holds hashes for every module version the build may load. Commit it. It is not
  a lockfile of chosen versions; go.mod is.

## Common tasks

| Goal | Command |
|---|---|
| Add or upgrade one dependency | `go get example.com/lib@v1.8.2` (or `@latest`, `@patch`) |
| Upgrade direct and indirect deps of a package | `go get -u ./...` then `go mod tidy` |
| Patch-level upgrades only | `go get -u=patch ./...` |
| Downgrade | `go get example.com/lib@v1.6.0` (may downgrade dependents too) |
| Remove a requirement | `go get example.com/lib@none` |
| Pin to an unreleased commit | `go get example.com/lib@<commit-sha>` (records a pseudo-version) |
| List available updates | `go list -m -u all` |
| See why a module is needed | `go mod why -m example.com/lib` and `go mod graph \| grep lib` |
| List versions of a module | `go list -m -versions example.com/lib` |
| Check go.mod/go.sum without writing | `go mod tidy -diff` (Go 1.23+; non-zero exit if dirty) |
| Verify cache integrity | `go mod verify` |
| Track a dev tool (Go 1.24+) | `go get -tool golang.org/x/tools/cmd/stringer@latest`, run with `go tool stringer` |
| Upgrade toolchain line | `go get go@1.25.0 toolchain@none` (raises the minimum for all users) |

After any change: `go mod tidy && go build ./... && go test ./...`. Review the go.mod and
go.sum diff; an upgrade that pulled in unrelated major bumps deserves a second look.

Raising the `go` line is a breaking change for library consumers on older toolchains. Do
it on purpose, never as a side effect of `go mod tidy` run with a newer local Go.

## Fixing common errors

| Error | Cause | Fix |
|---|---|---|
| `missing go.sum entry for module providing package` | go.sum incomplete | `go mod tidy` (or `go mod download <mod>`) |
| `ambiguous import: found package X in multiple modules` | A package moved between a module and its submodule | Upgrade both to versions where the split is complete; `go get mod@latest submod@latest` |
| `module declares its path as A but was required as B` | Fork or renamed module | `replace B => fork vX` in the app only, or fix the import path |
| `invalid version: module contains a go.mod file, so module path must match major version` | Tagged v2+ without `/v2` in module path | See major versions below |
| `410 Gone` / `verifying module: checksum mismatch` | Tag moved or private module checked against sum.golang.org | Never retag; set `GOPRIVATE` for private paths |
| `go: updates to go.mod needed; to update it: go mod tidy` | Running with `-mod=readonly` (default) after edits | Run tidy locally and commit; CI should fail, not fix |
| `go: downloading go1.x` then failure | `GOTOOLCHAIN=auto` with no network | Install the toolchain or ask for network approval |

## Major versions and releasing a library

Semantic import versioning: v0 and v1 share the base path; v2+ must change it.

```bash
# Major-branch layout (most common): same repo, path gets /v2
go mod edit -module github.com/acme/widget/v2
# rewrite imports inside the module
grep -rl 'github.com/acme/widget' --include='*.go' . | xargs sed -i '' 's#github.com/acme/widget\([/"]\)#github.com/acme/widget/v2\1#g'
go build ./... && go test ./...
git tag v2.0.0   # tag only after user confirmation; pushing tags is public and permanent
```

(`sed -i ''` is BSD/macOS; use `sed -i` on GNU.) Check the rewrite did not double-apply
(`/v2/v2`).

Release rules:

- Tags are immutable. The proxy and checksum DB cache them forever. A bad release gets a new
  version plus a `retract` line, never a re-tag:

  ```go
  retract (
      v1.4.0 // Panics on empty config; use v1.4.1.
      [v1.5.0, v1.5.2] // Wrong module path in generated code.
  )
  ```
  Publish the retraction in a newer version (for example v1.5.3) so `go list -m -u` sees it.
- Submodules in a monorepo are tagged with a prefix: `tools/lint/v0.3.0` for module
  `github.com/acme/repo/tools/lint`.
- Ask the user before creating or pushing any tag; it publishes the version to the public
  proxy as soon as someone requests it.

Before tagging, run the bundled checker, which flags local-path replaces, major-version
mismatches between tags and the module path, pseudo-version requirements and a committed
go.work:

```bash
python3 scripts/check_gomod.py path/to/module   # exit 1 on errors, 0 when release-ready
```

## Workspaces (go.work)

Use a workspace to develop several modules together without replace directives.

```bash
go work init ./api ./worker ./shared
go work use ./tools/lint          # add another module
go work sync                      # push workspace build list back into each go.mod
GOWORK=off go build ./...         # build one module exactly as consumers will
```

| Situation | Choice |
|---|---|
| Local hacking across repos | go.work, not committed (add to .gitignore) |
| Monorepo where all modules always release together | Commit go.work; CI must still run `GOWORK=off` per module |
| One module, needs a forked dependency | `replace` in the app's go.mod, never in a library |
| Want a single version for everything | Consider one module instead of many; multiple modules add release cost |

Each module still needs a correct go.mod on its own. CI that only builds with go.work hides
missing requirements; run `GOWORK=off go mod tidy -diff` in each module directory.

## Private modules

```bash
go env -w GOPRIVATE='github.com/acme/*,gitlab.example.com'
# GOPRIVATE sets GONOPROXY and GONOSUMDB defaults: no public proxy, no public checksum DB
```

Authentication for the underlying git fetch (pick one, documented in AGENTS.md or README):

- HTTPS with a token in `~/.netrc` (`machine github.com login x-access-token password <token>`);
  ask the user to create it, never write a token yourself.
- SSH rewrite: `git config --global url."git@github.com:".insteadOf "https://github.com/"`.
- Go 1.24+ also supports `GOAUTH` for credential helpers; see `go help goauth`.
- Corporate proxy (Athens, Artifactory, GOPROXY-compatible): `GOPROXY=https://goproxy.corp,direct`
  and leave `GONOSUMDB` covering private paths.

In CI, set `GOPRIVATE` in the job env and inject the token as a secret; do not commit
`.netrc` or tokens into Dockerfiles. For Docker builds use BuildKit secrets
(`RUN --mount=type=secret,id=netrc,target=/root/.netrc go mod download`).

## Vendoring

`go mod vendor` copies dependencies into `vendor/`; the go command then uses it automatically
when the `go` line is 1.14+. Choose it only for hermetic or air-gapped builds. Re-run after
every go.mod change; `go build` fails with "inconsistent vendoring" otherwise. Workspaces
use `go work vendor`.

## Gotchas

- `go get` in a directory outside any module, or with `GOFLAGS=-mod=mod` in CI, silently
  rewrites go.mod. CI should use the default readonly mode.
- `go install pkg@version` ignores the current module's go.mod; use it for one-off tools,
  and the `tool` directive for tools the repo pins.
- `// indirect` comments are maintained by tidy; do not hand-edit them.
- A pseudo-version like `v0.0.0-20250612093011-4f1c2a9e8b7d` is fine during development,
  but releasing a library that requires one forces it on every consumer.
- `go mod tidy` considers all build tags and platforms; a dependency used only under
  `//go:build windows` is still kept. That is correct; do not delete it by hand.
- Module path case matters, and the proxy escapes uppercase letters (`!acme`); mismatched
  case between import and go.mod causes "case-insensitive import collision".

## Verification

```bash
go mod tidy -diff                 # empty output
go mod verify                     # all modules verified
GOFLAGS=-mod=readonly go build ./... && go test ./...
govulncheck ./...                 # if installed; needs network for the vuln DB
```

If tidy keeps changing files between runs, look for build-tag-specific imports or a
go.work overriding versions (`GOWORK=off` and re-run).

## Report template

```markdown
**Change:** upgraded github.com/jackc/pgx/v5 v5.6.0 -> v5.7.4
**Side effects:** golang.org/x/crypto v0.31.0 -> v0.36.0 (required by pgx)
**go line:** unchanged (1.23)
**Checks:** go mod tidy -diff clean; go test ./... pass; govulncheck: no findings
**Needs decision:** none / tag v2.0.0 once you confirm
```
