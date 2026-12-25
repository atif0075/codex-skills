---
name: readme-writing
description: Writes and repairs README.md files so a new user goes from landing on the repo to a working first result in about five minutes - one-line pitch, verified install and quickstart commands, a minimal usage example with real output, configuration, and links out for depth. Includes a stdlib Python checker for broken relative links, untagged code fences and missing sections. Use when creating a README for a new project, library or CLI, when the README is outdated or a wall of badges, or before open-sourcing or publishing a package.
license: MIT
---

# README writing

A README works when a stranger can answer "what is this, is it for me, how do I run it"
from the first screen, and every command in it succeeds on a clean machine. It is a front
door, not the whole house: depth lives in docs and is linked.

## Inspect before writing

The README must describe the project as it is. Collect facts first:

```bash
cat AGENTS.md CONTRIBUTING.md 2>/dev/null | head -80   # house conventions, test command
ls; git log --oneline -5                                # layout, activity
cat package.json pyproject.toml Cargo.toml go.mod 2>/dev/null | head -60
ls .github/workflows 2>/dev/null                        # what CI actually runs
cat LICENSE 2>/dev/null | head -3
```

Record: package name as published (npm/PyPI/crates name may differ from the repo name),
minimum runtime version (`engines`, `requires-python`, `rust-version`, `go` directive),
entry points (`bin`, `[project.scripts]`), required env vars (grep for `process.env`,
`os.environ`, `os.Getenv`), and the license identifier.

## Classify the project

| Project type | First code block shows | Must also have |
|---|---|---|
| Library | Install, then a 5-15 line import-and-call example with output | Supported versions, link to API reference |
| CLI tool | Install, then one real command and its output | Common flags table or `--help` excerpt |
| Application / service | Clone, configure, run locally | Required env vars table, ports, data setup |
| Template / starter | How to create a new project from it | What to rename, what to delete |
| Internal monorepo package | How to run and test it inside the repo | Owner team, where it is deployed |

## Section order

Use this order; drop sections that do not apply, never pad with empty ones.

1. **Name and one-line description.** What it does, for whom, in under 20 words. No
   "a modern, blazing-fast...". Say the noun: "A Python client for the Acme Billing API".
2. **Badges (optional, at most 4).** CI status, package version, license, coverage. More
   is noise.
3. **Why / when to use it (2-4 bullets).** Include one bullet on when not to use it if
   there is an obvious alternative.
4. **Install.** The exact command for the main package manager; alternatives below.
5. **Quickstart.** The smallest end-to-end example that produces visible output. Show the
   output.
6. **Usage.** Two to five common tasks, each a heading plus a code block.
7. **Configuration.** Table of env vars or options: name, default, required, meaning.
8. **Documentation.** Links to full docs, API reference, examples folder.
9. **Contributing / development.** How to run tests locally, or a link to CONTRIBUTING.md.
10. **License.** One line with the SPDX identifier and a link to LICENSE.

Optional when they earn their place: a short GIF or screenshot for visual tools (under
~2 MB, with alt text), a compatibility matrix, a FAQ of real questions from issues,
security reporting (or link to SECURITY.md).

## Workflow

```
- [ ] 1. Gather facts (commands above); list runtime versions and env vars
- [ ] 2. Write the one-line description and the quickstart first
- [ ] 3. Run install + quickstart in a clean environment; paste real output
- [ ] 4. Fill remaining sections from the order above
- [ ] 5. Run scripts/check_readme.py and fix every finding
- [ ] 6. Read the first screen (about 25 lines rendered) cold: does it answer what/who/how?
```

### Proving the quickstart

Run it where cached state cannot hide problems:

```bash
# Python
python3 -m venv /tmp/rdm && . /tmp/rdm/bin/activate && pip install -e . && python examples/quickstart.py
# Node
cd "$(mktemp -d)" && npm init -y >/dev/null && npm install /path/to/repo && node -e "require('pkg')"
# Containerised, closest to a stranger's machine
docker run --rm -v "$PWD":/src -w /src python:3.12-slim sh -c "pip install . && mytool --version"
```

Package installs need network; in a Codex sandbox with network off, ask for approval or
state in the report that the quickstart was not executed. Never present unexecuted
commands as verified.

## Writing rules

- Commands are copy-pasteable: no `$ ` prompt prefix inside blocks that users copy, or use
  `console` blocks consistently with prompts and output.
- Every code block has a language tag (`bash`, `python`, `toml`, `text` for output).
- Placeholders are obvious and explained: `export ACME_API_KEY=<your key from dashboard>`.
- State the minimum runtime: "Requires Python 3.10+" right at Install.
- Prefer one recommended install path; put alternatives (Homebrew, binaries, from source)
  in a collapsed `<details>` block or a later section.
- Relative links for files in the repo (`docs/config.md`), so they work on forks and in
  package registries that render them. Note: npm and PyPI render relative image paths
  poorly; use absolute raw URLs for images in published package READMEs.
- Keep it under roughly 300 lines. Move long reference material to `docs/`.

## Example skeleton

````markdown
# acme-billing

Python client for the Acme Billing API: typed models, automatic retries and pagination.

[![CI](https://github.com/acme/acme-billing/actions/workflows/ci.yml/badge.svg)](https://github.com/acme/acme-billing/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/acme-billing)](https://pypi.org/project/acme-billing/)

## Install

Requires Python 3.10+.

```bash
pip install acme-billing
```

## Quickstart

```python
from acme_billing import Client

client = Client(api_key="sk_test_...")
invoice = client.invoices.get("inv_123")
print(invoice.total, invoice.currency)
```

```text
4200 EUR
```

## Configuration

| Variable | Default | Required | Meaning |
|---|---|---|---|
| `ACME_API_KEY` | none | yes | Secret key from the dashboard |
| `ACME_TIMEOUT` | `10` | no | Request timeout in seconds |

## License

MIT, see [LICENSE](LICENSE).
````

## Checker script

```bash
python3 scripts/check_readme.py README.md            # human-readable findings
python3 scripts/check_readme.py README.md --strict   # warnings also fail (exit 1)
```

It reports broken relative links and images, code fences without a language, missing
title, missing install/usage sections, leftover TODO/lorem placeholders, too many badges,
and a first code block that starts too far down. It does not fetch external URLs; for
those run `lychee README.md` when network is available.

## Gotchas

- Install command uses the repo name while the published package name differs.
- Quickstart silently depends on an env var or a running database that the README never
  mentions. Run it in a clean shell to catch this.
- Badges pointing at a deleted workflow file render as broken images forever.
- Copying `--help` output by hand drifts; regenerate it from the tool at write time.
- README duplicated into a docs site and edited in two places. Make one the source and
  include or link the other.
- Do not invent features, benchmarks or roadmap promises the code does not support.

## Verification

- `python3 scripts/check_readme.py README.md` exits 0.
- Install and quickstart executed in a clean environment in this session, with the pasted
  output matching what you saw.
- The first rendered screen states what it is, who it is for, and how to install.
- If the project publishes to a registry, preview how it renders there (relative image
  paths are the usual breakage).

## Report

```markdown
**README:** rewritten (212 lines, was 540)
**Quickstart verified:** yes, python:3.12-slim container, output pasted from run
**Checker:** 0 errors, 0 warnings
**Moved out:** full option reference to docs/configuration.md
**Needs owner input:** support policy for Python 3.9 (README now says 3.10+)
```
