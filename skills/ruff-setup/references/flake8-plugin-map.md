# Mapping existing Python tooling to Ruff

Read this while migrating, to translate an existing flake8 / isort / Black / pylint setup
into `select` codes and settings. Confirm any code with `ruff rule <CODE>` or
`ruff linter`, since prefixes occasionally change between Ruff releases (for example
flake8-type-checking moved from `TCH` to `TC`).

## Tools and flake8 plugins to rule prefixes

| Existing tool or plugin | Ruff prefix | Notes |
|---|---|---|
| pycodestyle | `E`, `W` | Ruff's default selects only `E4`, `E7`, `E9`; whitespace rules overlap with the formatter |
| pyflakes | `F` | Default-on |
| autoflake | `F401`, `F841` with `--fix` | Unused imports and variables |
| mccabe | `C90` | Threshold via `lint.mccabe.max-complexity` |
| isort | `I` | Run with `ruff check --select I --fix`; `ruff format` does not sort imports |
| pyupgrade | `UP` | Respects `target-version` / `requires-python` |
| flake8-bugbear | `B` | High value, low noise; add to every project |
| flake8-comprehensions | `C4` | |
| flake8-simplify | `SIM` | Some suggestions are taste; ignore individual codes freely |
| flake8-bandit | `S` | Ignore `S101` (assert) under tests |
| flake8-builtins | `A` | |
| flake8-print | `T20` | Good for libraries and services; skip for CLIs that print by design |
| flake8-debugger | `T10` | |
| flake8-pytest-style | `PT` | |
| flake8-quotes | `Q` | Conflicts with the formatter; leave off when using `ruff format` |
| flake8-commas | `COM` | `COM812` conflicts with the formatter; leave off |
| flake8-implicit-str-concat | `ISC` | `ISC001` may conflict with the formatter; Ruff warns if so |
| flake8-annotations | `ANN` | Usually redundant when mypy or pyright enforce annotations |
| flake8-type-checking | `TC` | Formerly `TCH` |
| flake8-tidy-imports | `TID` | Banned imports via `lint.flake8-tidy-imports.banned-api` |
| flake8-import-conventions | `ICN` | `import numpy as np` style aliases |
| flake8-use-pathlib | `PTH` | |
| flake8-return | `RET` | |
| flake8-unused-arguments | `ARG` | |
| flake8-datetimez | `DTZ` | Naive datetime detection |
| flake8-errmsg | `EM` | |
| flake8-logging-format | `G` | |
| flake8-logging | `LOG` | |
| flake8-pie | `PIE` | |
| flake8-raise | `RSE` | |
| flake8-self | `SLF` | |
| flake8-boolean-trap | `FBT` | Noisy on existing code |
| flake8-async | `ASYNC` | |
| flake8-blind-except | `BLE` | |
| flake8-no-pep420 | `INP` | Missing `__init__.py` |
| flake8-2020 | `YTT` | |
| flake8-future-annotations | `FA` | |
| flake8-django | `DJ` | |
| flake8-slots | `SLOT` | |
| flake8-gettext | `INT` | |
| pep8-naming | `N` | |
| pydocstyle | `D` | Pick a convention: `lint.pydocstyle.convention = "google"` (or `numpy`, `pep257`) |
| pydoclint / darglint | `DOC` | Partial coverage; check `ruff linter` for current status |
| eradicate | `ERA` | Commented-out code |
| pandas-vet | `PD` | |
| NumPy-specific | `NPY` | |
| pylint | `PLC`, `PLE`, `PLR`, `PLW` | Subset of pylint; no cross-module inference |
| tryceratops | `TRY` | |
| flynt | `FLY` | |
| perflint | `PERF` | |
| refurb | `FURB` | |
| FastAPI | `FAST` | |
| Airflow | `AIR` | |
| Ruff-specific | `RUF` | Includes `RUF100` (unused `noqa`) |

Plugins with no Ruff equivalent (check before promising parity): wemake-python-styleguide,
flake8-spellcheck, flake8-cognitive-complexity, custom in-house flake8 plugins. Either
keep flake8 running only those plugins (`flake8 --select=<their codes>`) or drop them with
the user's agreement.

## Settings translation

| Old setting | Ruff setting |
|---|---|
| flake8 `max-line-length` / Black `line-length` | `line-length` (top level `[tool.ruff]`) |
| flake8 `max-complexity` | `[tool.ruff.lint.mccabe] max-complexity` |
| flake8 `extend-ignore`, `ignore` | `[tool.ruff.lint] ignore` |
| flake8 `select`, `extend-select` | `[tool.ruff.lint] select`, `extend-select` |
| flake8 `per-file-ignores` | `[tool.ruff.lint.per-file-ignores]` with glob keys |
| flake8 `exclude` | `extend-exclude` (keeps Ruff's defaults such as `.venv`) |
| isort `profile = "black"` | Default behaviour is Black-compatible; nothing to set |
| isort `known_first_party` | `[tool.ruff.lint.isort] known-first-party` |
| isort `force_single_line` | `[tool.ruff.lint.isort] force-single-line = true` |
| isort `combine_as_imports` | `[tool.ruff.lint.isort] combine-as-imports = true` |
| Black `skip-string-normalization` | `[tool.ruff.format] quote-style = "preserve"` |
| Black `skip-magic-trailing-comma` | `[tool.ruff.format] skip-magic-trailing-comma = true` |
| Black `target-version` | `target-version`, or let Ruff read `project.requires-python` |
| pylint `max-args` | `[tool.ruff.lint.pylint] max-args` |
| pylint `disable=` comments | `# noqa: PLR0913` style comments (pylint comments are ignored) |

## Inline suppressions

- flake8 `# noqa: E501` comments work unchanged in Ruff.
- File-level: `# ruff: noqa: F401` (a bare `# flake8: noqa` is also honoured).
- `# type: ignore` and `# pylint: disable` are not Ruff suppressions.
- After migration, enable `RUF100` once to delete `noqa` comments that no longer
  suppress anything: `ruff check --extend-select RUF100 --fix`.
