#!/usr/bin/env python3
"""Static audit of a Dockerfile for common production mistakes.

Usage: python3 dockerfile_audit.py path/to/Dockerfile
Exit code: 0 = no errors (warnings allowed), 1 = errors found, 2 = usage problem.
Standard library only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SECRET_WORDS = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|ACCESS_KEY)", re.I)
INSTALL_CMDS = re.compile(
    r"\b(npm (ci|install)|pnpm install|yarn( install)?\b|pip install|uv sync|poetry install|"
    r"go mod download|bundle install|cargo (build|fetch)|composer install|mvn |gradle )"
)


def logical_lines(text: str) -> list[tuple[int, str]]:
    """Join backslash continuations; return (starting line number, instruction)."""
    out: list[tuple[int, str]] = []
    buf, start = "", 0
    heredoc_end: str | None = None
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if heredoc_end is not None:
            buf += "\n" + line
            if line.strip() == heredoc_end:
                out.append((start, buf))
                buf, heredoc_end = "", None
            continue
        if not buf and (not line.strip() or line.lstrip().startswith("#")):
            continue
        if not buf:
            start = n
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        m = re.search(r"<<-?['\"]?(\w+)['\"]?", buf)
        if m and buf.split(None, 1)[0].upper() in {"RUN", "COPY"}:
            heredoc_end = m.group(1)
            continue
        out.append((start, buf))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


def audit(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    lines = logical_lines(path.read_text(encoding="utf-8"))
    stages = 0
    stage_names: set[str] = set()
    last_user: str | None = None
    copied_all_at = None
    final_cmd_shell_form = False

    for n, instr in lines:
        parts = instr.split(None, 1)
        op = parts[0].upper()
        args = parts[1] if len(parts) > 1 else ""

        if op == "FROM":
            stages += 1
            last_user = None
            copied_all_at = None
            tokens = [t for t in args.split() if not t.startswith("--")]
            image = tokens[0] if tokens else ""
            if len(tokens) >= 3 and tokens[1].upper() == "AS":
                stage_names.add(tokens[2].lower())
            if image.lower() in stage_names or image == "scratch" or image.startswith("$"):
                continue
            if "@sha256:" in image:
                continue
            name_part = image.rsplit("/", 1)[-1]
            if ":" not in name_part:
                errors.append(f"line {n}: base image '{image}' has no tag (implicit :latest)")
            elif name_part.endswith(":latest"):
                errors.append(f"line {n}: base image '{image}' uses :latest")
            else:
                warnings.append(f"line {n}: '{image}' is tag-pinned but not digest-pinned")

        elif op == "USER":
            last_user = args.strip()

        elif op in {"ARG", "ENV"}:
            key = re.split(r"[=\s]", args.strip(), maxsplit=1)[0]
            if SECRET_WORDS.search(key):
                errors.append(f"line {n}: {op} {key} looks like a secret; use RUN --mount=type=secret")

        elif op == "ADD":
            if re.search(r"https?://", args):
                warnings.append(f"line {n}: ADD with a URL; prefer RUN curl with checksum or COPY")
            elif not re.search(r"\.(tar|tgz|tar\.gz|tar\.xz|tar\.bz2)\b", args):
                warnings.append(f"line {n}: ADD used for plain files; use COPY")

        elif op == "COPY":
            srcs = [t for t in args.split() if not t.startswith("--")]
            if "--from" not in args and srcs[:1] == ["."]:
                copied_all_at = n

        elif op == "RUN":
            if "apt-get install" in args:
                if "--no-install-recommends" not in args:
                    warnings.append(f"line {n}: apt-get install without --no-install-recommends")
                if "rm -rf /var/lib/apt/lists" not in args and "type=cache" not in args:
                    warnings.append(f"line {n}: apt lists not removed in the same RUN")
                if "apt-get update" not in args:
                    errors.append(f"line {n}: apt-get install without apt-get update in the same RUN")
            elif re.search(r"apt-get update\s*$", args.strip()):
                errors.append(f"line {n}: apt-get update alone in a RUN layer goes stale in cache")
            if "apk add" in args and "--no-cache" not in args:
                warnings.append(f"line {n}: apk add without --no-cache")
            if INSTALL_CMDS.search(args) and copied_all_at is not None:
                warnings.append(
                    f"line {n}: dependency install runs after 'COPY . .' (line {copied_all_at}); "
                    "copy manifests first so the install layer stays cached"
                )
            if re.search(r"curl[^|]*\|\s*(ba)?sh", args):
                warnings.append(f"line {n}: piping curl into a shell; verify a checksum instead")

        elif op in {"CMD", "ENTRYPOINT"}:
            final_cmd_shell_form = not args.strip().startswith("[")
            if final_cmd_shell_form:
                warnings.append(f"line {n}: {op} in shell form; SIGTERM will not reach the app")
            if re.search(r"\bnpm (start|run)\b", args):
                warnings.append(f"line {n}: starting via npm; run node directly so signals arrive")

    if stages == 0:
        errors.append("no FROM instruction found")
    if last_user is None or last_user.split(":")[0] in {"root", "0"}:
        errors.append("final stage runs as root; add a non-root USER (numeric uid preferred)")
    elif not last_user.split(":")[0].isdigit():
        warnings.append(f"final USER '{last_user}' is a name; a numeric uid lets runAsNonRoot verify it")
    if not (path.parent / ".dockerignore").exists() and not Path(str(path) + ".dockerignore").exists():
        warnings.append("no .dockerignore next to the Dockerfile; .git and node_modules enter the context")
    if stages == 1:
        warnings.append("single-stage build; build tools and sources likely ship in the image")
    return errors, warnings


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"not a file: {path}", file=sys.stderr)
        return 2
    errors, warnings = audit(path)
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARN    {w}")
    print(f"\n{path}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
