#!/usr/bin/env python3
"""handbook_check.py - flag handbook pages that have drifted from the code.

Stdlib only. Read-only. Run from the repository root.

For every Markdown file under DOCS_DIR it extracts and verifies:
  paths     relative links and backticked paths (src/app.py, docs/x.md, ./scripts/run.sh)
            -> must exist in the repo
  scripts   `npm run X`, `pnpm X` / `pnpm run X`, `yarn X`, `bun run X`
            -> X must be a script in a package.json (root or any workspace)
            `make X` -> target X in a Makefile; `just X` -> recipe in a justfile
  env vars  backticked ALL_CAPS_WITH_UNDERSCORE names -> must appear in .env.example /
            .env.sample / config files or source code
  review    YAML front matter `owner:` and `last_reviewed: YYYY-MM-DD`
            -> missing owner, or review older than --max-age-days, is reported
  drift     files referenced by a page that changed in git after the page last
            changed, by more than --drift-days -> "possibly stale"

Exit codes: 0 clean, 1 broken references (or stale with --strict), 2 bad input.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

SKIP = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "target"}
CODE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rb", ".java", ".kt", ".cs", ".php", ".rs",
            ".yml", ".yaml", ".toml", ".json", ".env", ".sh", ".tf", ".ini", ".cfg", ".properties"}
LINK = re.compile(r"\]\((?!https?://|mailto:|#)([^)\s#]+)")
TICK = re.compile(r"`([^`\n]+)`")
PATHLIKE = re.compile(r"^\.{0,2}/?[\w.\-]+(/[\w.\-]+)+/?$|^[\w\-]+\.(md|py|js|ts|json|ya?ml|toml|sh|go|rb|sql|tf)$")
ENVLIKE = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$")
RUNNER = re.compile(r"\b(npm run|pnpm run|pnpm|yarn run|yarn|bun run)\s+([\w:\-\.]+)")
MAKE = re.compile(r"\bmake\s+([\w\-\.]+)")
JUST = re.compile(r"\bjust\s+([\w\-]+)")
PNPM_BUILTIN = {"install", "i", "add", "remove", "update", "up", "exec", "dlx", "run", "test", "-r", "--filter",
                "why", "list", "ls", "import", "dedupe", "store", "outdated", "audit", "create", "init", "publish"}
YARN_BUILTIN = {"install", "add", "remove", "up", "upgrade", "dlx", "run", "workspace", "workspaces", "why",
                "info", "init", "set", "config", "npm", "plugin", "cache", "test"}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("docs_dir", nargs="?", default="docs/handbook")
    p.add_argument("--max-age-days", type=int, default=180)
    p.add_argument("--drift-days", type=int, default=30)
    p.add_argument("--strict", action="store_true", help="exit 1 on stale/review findings too")
    p.add_argument("--json", dest="json_out")
    return p.parse_args()


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def walk(root):
    for d, dirnames, files in os.walk(root):
        dirnames[:] = [x for x in dirnames if x not in SKIP]
        for f in files:
            yield os.path.join(d, f)


def collect_targets():
    scripts, make, just = set(), set(), set()
    env_text = []
    for path in walk("."):
        base = os.path.basename(path)
        if base == "package.json":
            try:
                with open(path, encoding="utf-8") as fh:
                    scripts |= set((json.load(fh).get("scripts") or {}).keys())
            except (OSError, ValueError):
                pass
        elif base in ("Makefile", "makefile", "GNUmakefile") or base.endswith(".mk"):
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = re.match(r"^([A-Za-z0-9_.\-]+)\s*:(?!=)", line)
                    if m:
                        make.add(m.group(1))
        elif base.lower() in ("justfile", ".justfile"):
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = re.match(r"^@?([A-Za-z0-9_\-]+)(\s+[^:=]*)?:(?!=)", line)
                    if m:
                        just.add(m.group(1))
        if os.path.splitext(path)[1] in CODE_EXT or base.startswith(".env") or base in ("Dockerfile",):
            try:
                if os.path.getsize(path) < 2_000_000:
                    with open(path, encoding="utf-8", errors="replace") as fh:
                        env_text.append(fh.read())
            except OSError:
                pass
    return scripts, make, just, "\n".join(env_text)


def front_matter(text):
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    fm = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip("'\"")
    return fm


def main():
    a = parse_args()
    if not os.path.isdir(a.docs_dir):
        print(f"error: {a.docs_dir} not found (run from repo root)", file=sys.stderr)
        return 2
    scripts, make, just, env_text = collect_targets()
    today = dt.date.today()
    broken, stale, review = [], [], []
    pages = sorted(p for p in walk(a.docs_dir) if p.endswith(".md"))
    for page in pages:
        with open(page, encoding="utf-8") as fh:
            text = fh.read()
        rel = os.path.relpath(page)
        body = re.sub(r"(?s)^---.*?\n---", "", text, count=1)
        refs = set()
        for m in LINK.finditer(body):
            target = os.path.normpath(os.path.join(os.path.dirname(page), m.group(1)))
            if not os.path.exists(target):
                broken.append((rel, "link", m.group(1)))
            else:
                refs.add(target)
        for m in TICK.finditer(body):
            tok = m.group(1).strip()
            if PATHLIKE.match(tok) and " " not in tok and not tok.startswith(("http", "@")):
                cand = tok[2:] if tok.startswith("./") else tok.lstrip("/")
                if os.path.exists(cand):
                    refs.add(os.path.normpath(cand))
                elif "/" in cand and not re.search(r"[<>*{}$]", cand):
                    broken.append((rel, "path", tok))
            elif ENVLIKE.match(tok) and tok not in env_text:
                broken.append((rel, "env var", tok))
        for runner, name in RUNNER.findall(body):
            if runner == "pnpm" and name in PNPM_BUILTIN or runner == "yarn" and name in YARN_BUILTIN:
                continue
            if name not in scripts:
                broken.append((rel, "script", f"{runner} {name}"))
        for name in MAKE.findall(body):
            if make and name not in make:
                broken.append((rel, "make target", name))
            elif not make:
                broken.append((rel, "make target", f"{name} (no Makefile found)"))
        for name in JUST.findall(body):
            if name not in just:
                broken.append((rel, "just recipe", name))
        fm = front_matter(text)
        if not fm.get("owner"):
            review.append((rel, "no owner in front matter"))
        lr = fm.get("last_reviewed")
        if lr:
            try:
                age = (today - dt.date.fromisoformat(lr)).days
                if age > a.max_age_days:
                    review.append((rel, f"last_reviewed {lr} ({age} days ago)"))
            except ValueError:
                review.append((rel, f"bad last_reviewed date {lr!r}"))
        else:
            review.append((rel, "no last_reviewed date"))
        page_ts = git("log", "-1", "--format=%ct", "--", page)
        if page_ts:
            for ref in sorted(refs):
                if os.path.isdir(ref):
                    continue
                ref_ts = git("log", "-1", "--format=%ct", "--", ref)
                if ref_ts and int(ref_ts) - int(page_ts) > a.drift_days * 86400:
                    days = (int(ref_ts) - int(page_ts)) // 86400
                    stale.append((rel, ref, days))
    print(f"# Handbook check: {len(pages)} pages in {a.docs_dir} ({today.isoformat()})\n")
    print(f"## Broken references ({len(broken)})\n")
    for p, kind, what in broken:
        print(f"- {p}: {kind} `{what}`")
    print(f"\n## Possibly stale: referenced file changed after the page ({len(stale)})\n")
    for p, ref, days in stale:
        print(f"- {p}: `{ref}` changed {days} days after the page's last edit")
    print(f"\n## Review metadata ({len(review)})\n")
    for p, why in review:
        print(f"- {p}: {why}")
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as fh:
            json.dump({"pages": len(pages), "broken": broken, "stale": stale, "review": review}, fh, indent=2)
    if broken or (a.strict and (stale or review)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
