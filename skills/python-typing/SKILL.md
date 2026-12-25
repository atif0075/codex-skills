---
name: python-typing
description: "Adds and tightens Python type hints checked by mypy or pyright - strict configs, per-module ratchets, generics with PEP 695 syntax, Protocols, TypedDict, overloads, ParamSpec and narrowing with TypeIs. Use when a user asks to add types to untyped code, turn on mypy --strict or pyright strict, fix type checker errors, type a decorator or generic container, or replace Any and type: ignore comments with real types."
license: MIT
---

# Python typing

Done well means: the checker runs in CI at a declared strictness, every public function has
complete annotations, `Any` appears only at real boundaries (untyped third-party code, raw
JSON), and every remaining `type: ignore` carries an error code and a reason.

## Before changing anything

1. Read `AGENTS.md` and `pyproject.toml` for the existing checker, its config section
   (`[tool.mypy]`, `[tool.pyright]`, `pyrightconfig.json`, `mypy.ini`) and the run command.
2. Find the minimum Python version (`requires-python`). It decides which syntax is legal:

| Feature | Needs |
|---|---|
| `list[int]`, `dict[str, X]` at runtime | 3.9 |
| `X \| None` at runtime | 3.10 |
| `Self`, `Required`/`NotRequired`, `assert_never`, `LiteralString` | 3.11 (else `typing_extensions`) |
| `def f[T](x: T)`, `class Box[T]`, `type Alias = ...` (PEP 695), `@override` | 3.12 |
| `TypeIs`, `ReadOnly`, type parameter defaults (PEP 696) | 3.13 |
| Annotations evaluated lazily by default (PEP 649/749) | 3.14 |

3. Run the checker once and save the baseline count: `mypy src | tail -1` or
   `pyright --outputjson | python3 -c "import json,sys;print(json.load(sys.stdin)['summary'])"`.
4. Install missing stubs only with approval if network is off: `types-requests`,
   `pandas-stubs`, or `mypy --install-types --non-interactive` (needs network).

## Choosing a checker

| Situation | Default |
|---|---|
| Repo already uses one | Keep it. Never add a second checker in the same change |
| New project, CLI and CI focus | mypy with `strict = true` |
| Editor-heavy team on VS Code / Pylance | pyright (or basedpyright) with `typeCheckingMode = "strict"` |
| Want very fast feedback on a large codebase | Astral `ty` or Meta `pyrefly` are usable but still young; keep mypy or pyright as the CI gate |

## Strict config with a ratchet

Turn strict on globally and loosen legacy modules explicitly. New code is strict on day one;
the override list only shrinks.

```toml
[tool.mypy]
python_version = "3.12"
strict = true
warn_unreachable = true
enable_error_code = ["ignore-without-code", "redundant-expr", "truthy-bool"]
files = ["src", "tests"]

[[tool.mypy.overrides]]
module = ["myapp.legacy.*", "myapp.scripts.*"]
disallow_untyped_defs = false
disallow_incomplete_defs = false
check_untyped_defs = true

[[tool.mypy.overrides]]
module = ["some_untyped_lib.*"]
ignore_missing_imports = true
```

```toml
[tool.pyright]
include = ["src", "tests"]
pythonVersion = "3.12"
typeCheckingMode = "strict"
reportMissingTypeStubs = "warning"
executionEnvironments = [{ root = "src" }]
# per-file opt-out while migrating: put "# pyright: basic" at the top of a legacy file
```

Order of work on an untyped package: leaf modules first (utils, models), then services,
then entry points. Each module leaves the override list in the same PR it becomes clean.

## Annotation rules

- Annotate every parameter and return of public functions, including `-> None`.
- Accept abstract, return concrete: parameters take `Iterable[T]`, `Mapping[K, V]`,
  `Sequence[T]`; returns give `list[T]`, `dict[K, V]`.
- Use `X | None`, never bare defaults like `def f(x: int = None)`.
- Prefer `object` over `Any` for "anything, and I will not touch it". `Any` silently
  disables checking; `object` forces narrowing before use.
- Raw JSON: parse into a `TypedDict` or a Pydantic model at the boundary instead of passing
  `dict[str, Any]` through the codebase.
- Constants: `Final`. Closed string sets: `Literal["asc", "desc"]` or an `enum.StrEnum`.

## Generics (3.12+ syntax first)

```python
from collections.abc import Callable, Iterable

def first[T](items: Iterable[T], default: T) -> T:
    for item in items:
        return item
    return default

class Registry[K, V]:
    def __init__(self) -> None:
        self._items: dict[K, V] = {}

    def register(self, key: K, value: V) -> None:
        self._items[key] = value

type Handler[E] = Callable[[E], None]   # generic type alias

def clamp[N: (int, float)](x: N, lo: N, hi: N) -> N:   # constrained
    return max(lo, min(x, hi))
```

Pre-3.12 equivalent: `T = TypeVar("T")` and `class Registry(Generic[K, V])`. Do not mix the
two styles in one class.

Rules: a type parameter used only once in a signature is a smell (use the concrete type or
`object`). Use a bound (`[T: Comparable]`) when you call methods on `T`.

## Protocols instead of base classes

```python
from typing import Protocol, runtime_checkable

class SupportsClose(Protocol):
    def close(self) -> None: ...

def shutdown(resources: list[SupportsClose]) -> None:
    for r in resources:
        r.close()
```

Any class with a matching `close` satisfies this without inheriting. Add
`@runtime_checkable` only when you need `isinstance`, and know it checks method names, not
signatures.

## Decorators keep signatures with ParamSpec

```python
import functools
from collections.abc import Awaitable, Callable

def retry[**P, R](times: int) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    def wrap(fn: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        @functools.wraps(fn)
        async def inner(*args: P.args, **kwargs: P.kwargs) -> R:
            for attempt in range(times):
                try:
                    return await fn(*args, **kwargs)
                except ConnectionError:
                    if attempt == times - 1:
                        raise
            raise AssertionError("unreachable")
        return inner
    return wrap
```

Use `Concatenate[Request, P]` when the decorator injects or strips a leading argument.

## Narrowing

```python
from typing import TypeIs, assert_never

def is_str_list(val: list[object]) -> TypeIs[list[str]]:
    return all(isinstance(x, str) for x in val)

def area(shape: Circle | Square) -> float:
    match shape:
        case Circle(radius=r):
            return 3.14159 * r * r
        case Square(side=s):
            return s * s
        case _:
            assert_never(shape)   # adding a new shape type becomes a type error here
```

Prefer `TypeIs` (3.13 / `typing_extensions`) over `TypeGuard`: it narrows in both the true
and false branches.

## Overloads for return types that depend on arguments

```python
from typing import Literal, overload

@overload
def load(path: str, *, raw: Literal[True]) -> bytes: ...
@overload
def load(path: str, *, raw: Literal[False] = ...) -> str: ...
def load(path: str, *, raw: bool = False) -> str | bytes:
    data = open(path, "rb").read()
    return data if raw else data.decode()
```

## Suppressions

- Always scoped: `# type: ignore[arg-type]  # lib stub wrong, fixed in v3` or
  `# pyright: ignore[reportArgumentType]`. `strict` in mypy includes `warn_unused_ignores`,
  so stale ignores fail the build.
- `cast()` is an assertion you cannot test. Prefer an `isinstance` check or `TypeIs` helper;
  use `cast` only where the runtime check is too expensive, with a comment.
- `TYPE_CHECKING` imports break circular imports; with `from __future__ import annotations`
  (or 3.14 lazy annotations) the names are not needed at runtime. Libraries that read
  annotations at runtime (Pydantic, FastAPI, dataclasses with `field` types) still need the
  real import.

## Gotchas

- `list[int]` is not assignable to `list[float]` (invariance). Take `Sequence[float]` in
  parameters that only read.
- `dict.get` returns `V | None`; strict mode will flag every unguarded use. Narrow once.
- Mutable default `def f(x: list[int] = [])` type-checks fine and is still a bug.
- `reveal_type(x)` is the fastest debugging tool; remove it before committing (pyright and
  mypy both report it).
- `py.typed` marker file is required for a package to export its inline types to users.
- Typing tests too (`files = ["src", "tests"]`) catches fixture misuse early, but give
  tests a looser override if the user wants speed over rigor.

## Verification

```bash
mypy                    # or: pyright / basedpyright
mypy --strict src/myapp/newmodule.py   # spot-check a module claimed clean
python -m pytest -q     # annotations must not change runtime behavior
```

- Error count is at or below the baseline; no new `Any` in public signatures
  (`mypy --disallow-any-expr` on one module, or grep for `: Any`).
- If an error resists, reduce it to a 10-line snippet and run the checker on that alone
  before adding an ignore.

## Report template

```markdown
**Checker:** mypy 1.x, strict on; 3 modules remain in overrides (legacy.billing, legacy.csv, scripts.*)
**Errors:** 412 -> 0 in strict scope
**Ignores:** 4, all coded, listed with reasons in the PR description
**Runtime check:** pytest 238 passed; no behavior changes
**Next:** move legacy.csv out of overrides (est. 30 errors)
```
