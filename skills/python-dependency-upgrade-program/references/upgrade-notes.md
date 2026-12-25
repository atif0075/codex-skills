# Upgrade notes: interpreter, Django, Pydantic v2, SQLAlchemy 2.0

Read in Phase 1d (interpreter removals) and Phase 3 (wave planning). Always cross-check
against the official "What's New" or migration guide for the exact versions involved;
this file lists what most often breaks, not everything.

## Interpreter removals and behaviour changes

| Version | Removed or changed | Replacement |
|---|---|---|
| 3.10 | `distutils` deprecated (removed in 3.12); `asyncio` loop parameter removals | `setuptools`, `sysconfig`, `shutil.which` |
| 3.11 | `asyncio.coroutine` decorator removed; `binascii.a2b_hqx` etc. removed | `async def` |
| 3.12 | `distutils`, `imp`, `asynchat`, `asyncore`, `smtpd` removed; `datetime.utcnow()` deprecated; `unittest` method aliases (`assertEquals`, `failUnless`...) removed | `importlib`, `asyncio`, `datetime.now(timezone.utc)`, canonical assert names |
| 3.12 | `setuptools` no longer preinstalled in venvs created with `venv` | declare build deps explicitly |
| 3.13 | "dead batteries" removed: `aifc`, `audioop`, `cgi`, `cgitb`, `chunk`, `crypt`, `imghdr`, `mailcap`, `msilib`, `nis`, `nntplib`, `ossaudiodev`, `pipes`, `sndhdr`, `spwd`, `sunau`, `telnetlib`, `uu`, `xdrlib`; `lib2to3` removed | PyPI replacements (for example `legacy-cgi`, `standard-*` backports), `shlex.quote` for `pipes.quote` |
| 3.14 | `ast.Num`, `ast.Str`, `ast.Bytes`, `ast.NameConstant`, `ast.Ellipsis` removed; asyncio child watcher APIs removed; annotations evaluated lazily (PEP 649), which changes code that reads `__annotations__` directly | `ast.Constant`; `annotationlib.get_annotations` |

Check how the project builds: `pyproject.toml` `requires-python`, classifiers, tox/nox
envs, `.python-version`, CI matrix, Dockerfile, and any `mypy`/`ruff` target version.

Mechanical modernization after the bump:

```bash
uvx ruff check --select UP --target-version py313 --fix .
# or, if the project does not use ruff:
uvx pyupgrade --py313-plus $(git ls-files '*.py')
```

## Django

Path: one feature release at a time (for example 4.2 -> 5.0 -> 5.1 -> 5.2). Deprecations
announced in release N are removed in N+2 (with the LTS cadence described in Django's
release process), so at each step the warnings tell you exactly what the next step breaks.

Per step:

```bash
python -Wa manage.py test                          # or the harvest script with pytest-django
uvx django-upgrade --target-version 5.1 $(git ls-files '*.py')
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
```

Things that commonly need attention (verify against each release's notes):

- `DEFAULT_AUTO_FIELD` warnings: set it explicitly rather than accepting generated migrations that alter primary keys.
- Removed `django.utils` helpers and renamed settings flagged by `RemovedInDjangoXXWarning`.
- Third-party apps: each must support the next Django version. Check their changelogs and
  `Framework :: Django :: X.Y` classifiers. An unmaintained app is a wave of its own (replace or vendor).
- Database backend minimums: newer Django versions drop old PostgreSQL/MySQL versions and
  old `psycopg2`; check the "Database backend" section of each release note.
- Python support: each Django release has a supported Python range in its release notes.
  Plan the interpreter wave and the Django waves so every intermediate combination is supported.

## Pydantic v1 to v2

Tool: `bump-pydantic` (from the Pydantic team) rewrites many patterns:

```bash
uvx bump-pydantic src/myapp          # review the diff; it leaves TODO comments where it cannot decide
```

Renames (v1 -> v2):

| v1 | v2 |
|---|---|
| `.dict()` | `.model_dump()` |
| `.json()` | `.model_dump_json()` |
| `.parse_obj(x)` | `.model_validate(x)` |
| `.parse_raw(s)` | `.model_validate_json(s)` |
| `.copy(update=...)` | `.model_copy(update=...)` |
| `.schema()` | `.model_json_schema()` |
| `.update_forward_refs()` | `.model_rebuild()` |
| `@validator` | `@field_validator` (classmethod, `mode='before'/'after'`) |
| `@root_validator` | `@model_validator(mode='before'/'after')` |
| `class Config:` | `model_config = ConfigDict(...)` |
| `orm_mode = True` | `from_attributes=True` |
| `allow_population_by_field_name` | `populate_by_name=True` |
| `BaseSettings` from `pydantic` | `pydantic-settings` package |
| `__fields__` | `model_fields` |
| `const=True` | `Literal[...]` |

Behaviour changes that tests catch only if they exist:

- Stricter coercion: v2 does not coerce some types v1 did (for example int to str in
  `str` fields). Run tests with real payloads, including old API clients' payloads.
- `Optional[X]` without a default is required in v2 (it was optional with `None` default in v1).
- JSON serialization of some types differs (for example datetimes, Decimals). If an API
  contract depends on it, add contract tests before the wave (`$contract-testing`).

Transition shim: `from pydantic import v1 as pydantic_v1` lets untouched modules keep v1
models during the wave. Do not mix v1 and v2 models in the same model tree. Check the Pydantic
documentation for the `pydantic.v1` namespace's support on the interpreter you target.

FastAPI: versions from 0.100 support Pydantic v2. Upgrade FastAPI to a v2-capable version in
the same wave as Pydantic or immediately before it, per FastAPI's release notes.

## SQLAlchemy 1.3/1.4 to 2.0

Path: 1.3 -> 1.4 (compatible bridge) -> fix all 2.0 warnings on 1.4 -> 2.0.

On 1.4:

```bash
SQLALCHEMY_WARN_20=1 python -W always::DeprecationWarning -m pytest
# or: harvest_warnings.py run --sqlalchemy-warn-20 ...
```

Enable 2.0 behaviour while still on 1.4 so the switch is a version bump only:

```python
engine = create_engine(url, future=True)
Session = sessionmaker(engine, future=True)
```

What breaks in 2.0 (and appears as `RemovedIn20Warning` on 1.4):

| 1.x pattern | 2.0 |
|---|---|
| `engine.execute(...)`, `connection.execute("SELECT ...")` | `with engine.connect() as conn: conn.execute(text("SELECT ..."))` |
| Library-level autocommit | explicit `conn.commit()` / `with engine.begin()` |
| `select([a, b])` | `select(a, b)` |
| `Query` (still available as legacy) | `session.execute(select(User).where(...)).scalars()` |
| `declarative_base()` | `class Base(DeclarativeBase): ...` (old function still works, deprecated) |
| `Column(...)` in ORM classes | `Mapped[int] = mapped_column(...)` (optional, enables typing) |
| `row.keys()`, mapping access on `Row` | `row._mapping["col"]`, `row.col` |
| `session.query(...).get(id)` | `session.get(Model, id)` |
| cascade_backrefs behaviour | backref cascades no longer add objects to the session implicitly |

Alembic: upgrade alongside; its migration scripts usually work unchanged, but `op.execute`
with raw strings should use `sa.text(...)`.

## Compatibility shim patterns

Keep all shims in one module so their removal is one grep away.

```python
# myapp/compat.py  -- remove in wave 6 (see upgrade report)
import sys

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

try:  # Pydantic v2
    from pydantic import field_validator as _field_validator
    PYDANTIC_V2 = True
except ImportError:  # Pydantic v1
    PYDANTIC_V2 = False

def model_to_dict(model):
    return model.model_dump() if PYDANTIC_V2 else model.dict()
```

Rules: a shim has a removal wave; it is tested on both sides (CI matrix); and no new code
calls the old API directly.
