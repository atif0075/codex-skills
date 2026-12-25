#!/usr/bin/env python3
"""Static audit of a Dockerfile for size, build-speed and safety problems.

Checks (id, severity):
  DF001 error   FROM uses :latest or no tag
  DF002 info    FROM not pinned by digest
  DF003 warn    single-stage build that runs build tools
  DF004 error   final stage runs as root (no USER, or USER root/0)
  DF005 warn    apt-get install without --no-install-recommends
  DF006 warn    apt lists not removed in the same RUN as apt-get install
  DF007 warn    COPY/ADD of the whole context before dependency install in the same stage
  DF008 warn    ADD used (prefer COPY; ADD of URLs/archives is implicit and unpinned)
  DF009 error   secret-looking ARG/ENV name or value
  DF010 info    package-manager install without a BuildKit cache mount
  DF011 info    no '# syntax=docker/dockerfile:1' directive
  DF012 warn    curl/wget piped to a shell
  DF013 warn    shell-form CMD/ENTRYPOINT (signals not delivered to the app)
  DF014 warn    no .dockerignore in the build context (needs --context)
  DF015 warn    apt-get upgrade / dist-upgrade in the image (update the base instead)

Python 3.8+ stdlib only. Read-only.
Exit codes: 0 no errors (or no --strict); 1 errors found with --strict; 2 usage/input error.

Example:
  dockerfile_audit.py Dockerfile --context . --markdown out/audit.md
"""
import argparse
import json
import os
import re
import sys

INSTALL_RE = re.compile(
    r"\b(npm (ci|install)|pnpm install|yarn( install)?\b|pip3? install|uv (sync|pip install)|poetry install|"
    r"go (mod download|build)|cargo (build|fetch)|mvn\b|gradle|\./gradlew|bundle install|composer install|"
    r"apk add|apt-get install|dnf install|yum install)", re.I)
BUILD_TOOL_RE = re.compile(r"\b(npm run build|go build|cargo build|mvn |gradle|\./gradlew|make\b|gcc|tsc\b|webpack|vite build)", re.I)
SECRET_NAME_RE = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY|CREDENTIALS?)", re.I)
SECRET_VALUE_RE = re.compile(r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY)")


def logical_lines(text):
    """Join continuation lines; yield (start_line_no, instruction, args)."""
    buf, start = "", None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        stripped = line.strip()
        if not buf and (not stripped or stripped.startswith("#")):
            continue
        if buf and stripped.startswith("#"):
            continue
        if start is None:
            start = n
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        parts = buf.strip().split(None, 1)
        yield start, parts[0].upper(), (parts[1] if len(parts) > 1 else "")
        buf, start = "", None
    if buf.strip():
        parts = buf.strip().split(None, 1)
        yield start, parts[0].upper(), (parts[1] if len(parts) > 1 else "")


def audit(text, context):
    findings = []

    def add(rule, sev, line, msg):
        findings.append({"rule": rule, "severity": sev, "line": line, "message": msg})

    first_line = text.lstrip().splitlines()[0] if text.strip() else ""
    if not re.match(r"#\s*syntax\s*=", first_line, re.I):
        add("DF011", "info", 1, "add '# syntax=docker/dockerfile:1' to get current BuildKit features")

    stages = []  # list of dicts
    cur = None
    for ln, ins, args in logical_lines(text):
        if ins == "FROM":
            m = re.match(r"(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", args, re.I)
            image = m.group(1) if m else args
            cur = {"line": ln, "image": image, "name": (m.group(2) if m else None), "user": None,
                   "copied_all": None, "installed": False, "build_tools": False}
            stages.append(cur)
            prior = {s["name"] for s in stages[:-1] if s["name"]}
            if image.lower() != "scratch" and image not in prior and not image.startswith("$"):
                ref = image.split("@")[0]
                tag = ref.rsplit(":", 1)[1] if ":" in ref.rsplit("/", 1)[-1] else None
                if tag is None or tag == "latest":
                    add("DF001", "error", ln, f"base '{image}' uses latest/no tag; pin a version")
                if "@sha256:" not in image:
                    add("DF002", "info", ln, f"base '{image}' not pinned by digest")
            continue
        if cur is None:
            continue
        if ins == "USER":
            cur["user"] = args.strip()
        elif ins in ("COPY", "ADD"):
            if ins == "ADD":
                add("DF008", "warn", ln, "ADD used; prefer COPY (ADD fetches URLs and unpacks archives implicitly)")
            srcs = [t for t in args.split() if not t.startswith("--")]
            if "--from" not in args and len(srcs) >= 2 and any(s in (".", "./") for s in srcs[:-1]):
                if cur["copied_all"] is None:
                    cur["copied_all"] = ln
        elif ins == "RUN":
            if INSTALL_RE.search(args):
                lang_dep = re.search(r"npm (ci|install)|pnpm install|yarn|pip3? install|uv sync|poetry install|"
                                     r"go mod download|bundle install|composer install", args, re.I)
                if lang_dep and cur["copied_all"] is None:
                    cur["installed"] = True  # dependencies installed before the full COPY: good
                elif lang_dep and not cur["installed"]:
                    add("DF007", "warn", ln, f"dependencies installed after copying the whole context (line "
                        f"{cur['copied_all']}); copy lockfiles first so source changes keep the cache")
                    cur["installed"] = True
                if "--mount=type=cache" not in args and not re.search(r"apt-get install|apk add|dnf install|yum install", args):
                    add("DF010", "info", ln, "package install without '--mount=type=cache'; rebuilds re-download")
            if BUILD_TOOL_RE.search(args):
                cur["build_tools"] = True
            if re.search(r"apt-get\s+(-\S+\s+)*install", args):
                if "--no-install-recommends" not in args:
                    add("DF005", "warn", ln, "apt-get install without --no-install-recommends")
                if "/var/lib/apt/lists" not in args and "--mount=type=cache,target=/var/lib/apt" not in args:
                    add("DF006", "warn", ln, "apt lists not removed in the same RUN (rm -rf /var/lib/apt/lists/*)")
            if re.search(r"apt-get\s+(-\S+\s+)*(dist-)?upgrade|apk upgrade", args):
                add("DF015", "warn", ln, "package upgrade inside the image; update the base image instead")
            if re.search(r"(curl|wget)[^|;&]*\|\s*(ba|z)?sh\b", args):
                add("DF012", "warn", ln, "remote script piped to a shell; download, verify checksum, then run")
        elif ins in ("ARG", "ENV"):
            for tok in re.split(r"\s+", args.strip()):
                name = tok.split("=", 1)[0]
                if SECRET_NAME_RE.search(name):
                    add("DF009", "error", ln, f"{ins} '{name}' looks like a secret; use RUN --mount=type=secret")
            if SECRET_VALUE_RE.search(args):
                add("DF009", "error", ln, f"{ins} contains a credential-looking value")
        elif ins in ("CMD", "ENTRYPOINT"):
            if not args.strip().startswith("["):
                add("DF013", "warn", ln, f"shell-form {ins}; use exec form [\"bin\", \"arg\"]")

    if not stages:
        add("DF000", "error", 1, "no FROM instruction found")
        return findings, stages
    final = stages[-1]
    user = (final["user"] or "").split(":")[0]
    if user in ("", "root", "0"):
        base = final["image"].lower()
        if not (":nonroot" in base or "nonroot" in base or base.startswith("cgr.dev/chainguard/")):
            add("DF004", "error", final["line"], "final stage runs as root; add a numeric non-root USER")
    if len(stages) == 1 and final["build_tools"]:
        add("DF003", "warn", final["line"], "single-stage build runs build tools; split into build and runtime stages")
    if context is not None and not os.path.exists(os.path.join(context, ".dockerignore")):
        add("DF014", "warn", 1, f"no .dockerignore in context {context}")
    return findings, stages


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dockerfile")
    p.add_argument("--context", help="build context dir (enables .dockerignore check)")
    p.add_argument("--json", help="write findings as JSON")
    p.add_argument("--markdown", help="write findings as markdown")
    p.add_argument("--strict", action="store_true", help="exit 1 if any error-severity finding")
    a = p.parse_args()
    try:
        with open(a.dockerfile, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    findings, stages = audit(text, a.context)
    order = {"error": 0, "warn": 1, "info": 2}
    findings.sort(key=lambda x: (order[x["severity"]], x["line"]))
    out = [f"# Dockerfile audit: {a.dockerfile}\n",
           f"Stages: {len(stages)} (" + ", ".join(f"{s['name'] or '-'}:{s['image']}" for s in stages) + ")",
           f"Findings: {sum(1 for x in findings if x['severity'] == 'error')} error, "
           f"{sum(1 for x in findings if x['severity'] == 'warn')} warn, "
           f"{sum(1 for x in findings if x['severity'] == 'info')} info\n",
           "| rule | severity | line | message |", "|---|---|---:|---|"]
    for x in findings:
        out.append(f"| {x['rule']} | {x['severity']} | {x['line']} | {x['message']} |")
    text_out = "\n".join(out)
    print(text_out)
    try:
        if a.markdown:
            with open(a.markdown, "w", encoding="utf-8") as f:
                f.write(text_out + "\n")
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(findings, f, indent=1)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.strict and any(x["severity"] == "error" for x in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
