#!/usr/bin/env python3
"""Line-based security audit of GitHub Actions workflow files.

Usage: python3 audit_workflows.py [.github/workflows]

Standard library only, no YAML parser: findings are heuristics with file:line so a
human can confirm them. Exits 1 when any finding is reported, 0 when clean.
"""
import re
import sys
from pathlib import Path

SHA_RE = re.compile(r"@[0-9a-f]{40}\b")
USES_RE = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^'\"\s#]+)")
UNTRUSTED = re.compile(
    r"\$\{\{\s*github\.(event\.(issue|pull_request|comment|review|review_comment|discussion|"
    r"head_commit|commits|pages)\b[^}]*|head_ref)\s*\}\}"
)
RISKY_TRIGGERS = ("pull_request_target", "workflow_run")


def audit(path: Path):
    findings = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    text = "\n".join(lines)
    has_top_permissions = any(re.match(r"^permissions\s*:", ln) for ln in lines)
    triggers_risky = [t for t in RISKY_TRIGGERS if re.search(rf"^\s*{t}\s*:|^on:.*\b{t}\b|^\s*-\s*{t}\s*$", text, re.M)]

    if not has_top_permissions:
        findings.append((1, "medium", "no top-level permissions block; token gets repo default"))

    in_run = False
    run_indent = 0
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        m = USES_RE.match(line)
        if m:
            ref = m.group(1)
            if ref.startswith("./") or ref.startswith("docker://"):
                if ref.startswith("docker://") and "@sha256:" not in ref:
                    findings.append((i, "medium", f"docker action not pinned by digest: {ref}"))
            elif not SHA_RE.search(ref):
                sev = "low" if ref.startswith(("actions/", "github/")) else "high"
                findings.append((i, sev, f"action not pinned to full SHA: {ref}"))
        if re.match(r"^\s*-?\s*run:\s*", line):
            in_run = True
            run_indent = len(line) - len(line.lstrip())
            body = line.split("run:", 1)[1]
            if UNTRUSTED.search(body):
                findings.append((i, "critical", "untrusted github.event field expanded inside run"))
            continue
        if in_run:
            indent = len(line) - len(line.lstrip())
            if stripped and indent <= run_indent:
                in_run = False
            elif UNTRUSTED.search(line):
                findings.append((i, "critical", "untrusted github.event field expanded inside run"))
        if re.search(r"secrets:\s*inherit", line):
            findings.append((i, "medium", "secrets: inherit passes every secret to the called workflow"))
        if re.search(r"permissions:\s*write-all", line):
            findings.append((i, "high", "permissions: write-all"))
        if triggers_risky and re.search(r"ref:\s*\$\{\{\s*github\.event\.pull_request\.head\.(sha|ref)", line):
            findings.append((i, "critical", f"{'/'.join(triggers_risky)} workflow checks out PR head code"))
        if "actions/checkout" in line and "persist-credentials: false" not in "\n".join(lines[i:i + 6]):
            findings.append((i, "low", "actions/checkout without persist-credentials: false"))
    return findings


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows")
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 2
    files = sorted([root] if root.is_file() else list(root.glob("*.yml")) + list(root.glob("*.yaml")))
    total = 0
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    for f in files:
        for line, sev, msg in sorted(audit(f), key=lambda x: (order[x[1]], x[0])):
            print(f"{sev:8} {f}:{line}  {msg}")
            total += 1
    print(f"\n{len(files)} workflow file(s) scanned, {total} finding(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
