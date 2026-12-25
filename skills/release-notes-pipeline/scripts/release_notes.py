#!/usr/bin/env python3
"""Turn a commit range (plus optional merged-PR metadata) into audience-specific release notes.

Sources
  --from REF --to REF      read commits with git log (non-merge commits, in --repo)
  --commits-file FILE      or read a file produced by:
                           git log --no-merges --format='%H%x1f%an%x1f%s%x1f%b%x1e' A..B > commits.txt
  --prs FILE               optional JSON from:
                           gh pr list --state merged --base main --limit 500 \
                             --json number,title,labels,body,mergeCommit,url
                           PRs are linked to commits by merge commit SHA or by "(#123)" in the subject.

Audiences (--audience)
  developer   every user-visible and internal change, grouped by type, with scope, PR link, short SHA
  customer    only features, fixes, performance, security, deprecations and breaking changes;
              uses a PR "release note" block when present; drops internal types; flags jargon
  json        structured entries for in-app "what's new" or a docs site data file

Release-note override in a PR body (customer text written by the author):
  ```release-note
  You can now export invoices as PDF.
  ```
  A block containing only NONE excludes the PR from customer notes.

Labels (configurable with --label-map JSON): skip-changelog / no-release-note exclude an entry;
breaking-change marks breaking; type:feature, type:bug, security, deprecation set the category.

Writing
  --out FILE                write notes to FILE (overwrites)
  --prepend FILE            insert notes at the top of FILE below its first heading
  Both are dry runs unless --write is given: without it the result is printed to stdout only.

Other
  --version X.Y.Z           version heading; --current-version X.Y.Z suggests the next semver
  --check                   exit 1 if non-conventional subjects, breaking changes without a
                            migration note, or customer entries flagged for rewrite exist

Exit codes: 0 ok, 1 --check found problems, 2 usage or git error.
Standard library only.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

HEADER = re.compile(r"^(?P<type>[a-zA-Z]+)(?:\((?P<scope>[^)]+)\))?(?P<bang>!)?:\s*(?P<desc>.+)$")
BREAKING_FOOTER = re.compile(r"^[ \t]*BREAKING[ -]CHANGE:\s*(?P<text>.+(?:\n(?![A-Za-z-]+: ).+)*)", re.M)
PR_REF = re.compile(r"\(#(\d+)\)\s*$")
NOTE_BLOCK = re.compile(r"```release-notes?\s*\n(.*?)```", re.S | re.I)
NOTE_SECTION = re.compile(r"^#+\s*release notes?\s*\n(.*?)(?=^#+\s|\Z)", re.S | re.I | re.M)

CATEGORIES = [
    ("breaking", "Breaking changes"),
    ("security", "Security"),
    ("feat", "New features"),
    ("fix", "Bug fixes"),
    ("perf", "Performance"),
    ("deprecation", "Deprecations"),
    ("revert", "Reverts"),
    ("docs", "Documentation"),
    ("internal", "Internal"),
]
CUSTOMER_CATS = {"breaking", "security", "feat", "fix", "perf", "deprecation"}
INTERNAL_TYPES = {"chore", "ci", "build", "test", "refactor", "style"}
DEFAULT_LABELS = {
    "skip": ["skip-changelog", "no-release-note", "changelog:skip"],
    "internal": ["internal", "audience:internal"],
    "breaking": ["breaking-change", "breaking"],
    "categories": {"type:feature": "feat", "enhancement": "feat", "feature": "feat",
                   "type:bug": "fix", "bug": "fix", "security": "security",
                   "deprecation": "deprecation", "performance": "perf", "documentation": "docs"},
}
JARGON = re.compile(r"(\b\w+\.(py|ts|js|go|rb|java|tsx|jsx)\b|\b[a-z]+_[a-z_]+\b|\b[a-z]+[A-Z]\w+\(|"
                    r"\bnull pointer\b|\bnpe\b|\brefactor|\bmiddleware\b|\bendpoint handler\b|\bregex\b|\bmutex\b)")


def git_commits(repo, ref_from, ref_to):
    rng = f"{ref_from}..{ref_to}" if ref_from else ref_to
    cmd = ["git", "-C", repo, "log", "--no-merges", "--format=%H%x1f%an%x1f%s%x1f%b%x1e", rng]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        msg = getattr(exc, "stderr", "") or str(exc)
        raise SystemExit(f"error: git log failed: {msg.strip()}")
    return out


def parse_log(raw):
    commits = []
    for rec in raw.split("\x1e"):
        rec = rec.strip("\n")
        if not rec.strip():
            continue
        parts = rec.split("\x1f")
        if len(parts) < 3:
            continue
        sha, author, subject = parts[0].strip(), parts[1], parts[2].strip()
        body = parts[3] if len(parts) > 3 else ""
        commits.append({"sha": sha, "author": author, "subject": subject, "body": body})
    return commits


def load_prs(path):
    if not path:
        return {}, {}
    with open(path, encoding="utf-8") as fh:
        prs = json.load(fh)
    by_num, by_sha = {}, {}
    for pr in prs:
        pr["label_names"] = [(lb.get("name") if isinstance(lb, dict) else str(lb)).lower() for lb in pr.get("labels", [])]
        by_num[int(pr["number"])] = pr
        mc = pr.get("mergeCommit") or {}
        if mc.get("oid"):
            by_sha[mc["oid"]] = pr
    return by_num, by_sha


def customer_note(pr):
    if not pr:
        return None
    body = pr.get("body") or ""
    m = NOTE_BLOCK.search(body) or NOTE_SECTION.search(body)
    if not m:
        return None
    text = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip()
    return text or None


def classify(commit, pr, labels_cfg):
    m = HEADER.match(commit["subject"])
    entry = {"sha": commit["sha"][:7], "author": commit["author"], "conventional": bool(m),
             "type": None, "scope": None, "desc": commit["subject"], "breaking": False,
             "breaking_note": None, "pr": None, "url": None, "category": "internal",
             "customer_text": None, "skip": False, "internal_only": False, "flags": []}
    if m:
        entry.update(type=m.group("type").lower(), scope=m.group("scope"), desc=m.group("desc").strip())
        entry["breaking"] = bool(m.group("bang"))
    fb = BREAKING_FOOTER.search(commit["body"] or "")
    if fb:
        entry["breaking"] = True
        entry["breaking_note"] = " ".join(fb.group("text").split())
    entry["desc"] = PR_REF.sub("", entry["desc"]).strip()

    t = entry["type"]
    if t == "feat":
        entry["category"] = "feat"
    elif t == "fix":
        entry["category"] = "fix"
    elif t == "perf":
        entry["category"] = "perf"
    elif t == "revert":
        entry["category"] = "revert"
    elif t == "docs":
        entry["category"] = "docs"
    elif t == "security" or t == "sec":
        entry["category"] = "security"
    elif t == "deprecate" or t == "deprecation":
        entry["category"] = "deprecation"
    else:
        entry["category"] = "internal"

    if pr:
        entry["pr"], entry["url"] = pr["number"], pr.get("url")
        names = pr["label_names"]
        if any(n in names for n in labels_cfg["skip"]):
            entry["skip"] = True
        if any(n in names for n in labels_cfg["internal"]):
            entry["internal_only"] = True
        if any(n in names for n in labels_cfg["breaking"]):
            entry["breaking"] = True
        for n in names:
            if n in labels_cfg["categories"]:
                entry["category"] = labels_cfg["categories"][n]
        note = customer_note(pr)
        if note and note.strip().upper() == "NONE":
            entry["internal_only"] = True
        elif note:
            entry["customer_text"] = note
    if entry["breaking"]:
        entry["category"] = "breaking"
        if not entry["breaking_note"] and not entry["customer_text"]:
            entry["flags"].append("breaking change without migration note (add a BREAKING CHANGE: footer or a release-note block)")
    if not entry["conventional"] and not pr:
        entry["flags"].append("subject is not a conventional commit")
    return entry


def customer_line(e):
    if e["customer_text"]:
        return e["customer_text"]
    text = e["desc"]
    text = text[0].upper() + text[1:] if text else text
    text = text.rstrip(".")
    if JARGON.search(text):
        e["flags"].append(f"customer text looks technical, rewrite: {text!r}")
    return text


def suggest_version(current, entries):
    if not current:
        return None
    try:
        major, minor, patch = (int(x) for x in current.lstrip("v").split(".")[:3])
    except ValueError:
        return None
    if any(e["category"] == "breaking" for e in entries):
        return f"{major + 1}.0.0" if major > 0 else f"0.{minor + 1}.0"
    if any(e["category"] == "feat" for e in entries):
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def render_markdown(entries, audience, version, date):
    lines = [f"## {version or 'Unreleased'} - {date}", ""]
    for cat, title in CATEGORIES:
        if audience == "customer" and cat not in CUSTOMER_CATS:
            continue
        items = [e for e in entries if e["category"] == cat]
        if audience == "customer":
            items = [e for e in items if not e["internal_only"]]
        if not items:
            continue
        lines += [f"### {title}", ""]
        for e in items:
            if audience == "customer":
                text = customer_line(e)
                lines.append(f"- {text}")
                if cat == "breaking" and e["breaking_note"]:
                    lines.append(f"  - **What to do:** {e['breaking_note']}")
            else:
                scope = f"**{e['scope']}:** " if e["scope"] else ""
                ref = f" ([#{e['pr']}]({e['url']}))" if e["pr"] and e["url"] else (f" (#{e['pr']})" if e["pr"] else "")
                lines.append(f"- {scope}{e['desc']}{ref} `{e['sha']}`")
                if e["breaking_note"]:
                    lines.append(f"  - BREAKING: {e['breaking_note']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_json(entries, version, date):
    out = []
    for e in entries:
        if e["internal_only"] or e["category"] not in CUSTOMER_CATS:
            continue
        out.append({"version": version, "date": date, "category": e["category"],
                    "text": customer_line(e), "breaking": e["breaking"],
                    "migration": e["breaking_note"], "pr": e["pr"], "sha": e["sha"]})
    return json.dumps(out, indent=2) + "\n"


def write_output(text, out, prepend, write):
    if not (out or prepend):
        sys.stdout.write(text)
        return
    target = out or prepend
    if prepend and os.path.exists(prepend):
        with open(prepend, encoding="utf-8") as fh:
            existing = fh.read()
        m = re.match(r"(# .*\n+(?:(?!## ).*\n)*)", existing)
        head = m.group(1) if m else ""
        new = head + text + "\n" + existing[len(head):]
    else:
        new = text
    if not write:
        print(f"[dry-run] would write {len(new.splitlines())} lines to {target}. Preview:\n", file=sys.stderr)
        sys.stdout.write(text)
        return
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(new)
    print(f"wrote {target}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--to", help="end ref for git log (use with --from)")
    src.add_argument("--commits-file")
    ap.add_argument("--from", dest="ref_from", help="start ref (exclusive), usually the previous tag")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--prs")
    ap.add_argument("--label-map", help="JSON file overriding label configuration")
    ap.add_argument("--audience", choices=["developer", "customer", "json"], default="developer")
    ap.add_argument("--version")
    ap.add_argument("--current-version")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--out")
    ap.add_argument("--prepend")
    ap.add_argument("--write", action="store_true", help="actually write --out/--prepend (default is dry run)")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    labels_cfg = DEFAULT_LABELS
    if args.label_map:
        with open(args.label_map, encoding="utf-8") as fh:
            labels_cfg = {**DEFAULT_LABELS, **json.load(fh)}

    if args.commits_file:
        with open(args.commits_file, encoding="utf-8") as fh:
            raw = fh.read()
    else:
        raw = git_commits(args.repo, args.ref_from, args.to)
    commits = parse_log(raw)
    by_num, by_sha = load_prs(args.prs)

    entries = []
    for c in commits:
        pr = by_sha.get(c["sha"])
        if not pr:
            m = PR_REF.search(c["subject"])
            if m:
                pr = by_num.get(int(m.group(1)))
        e = classify(c, pr, labels_cfg)
        if not e["skip"]:
            entries.append(e)

    version = args.version or suggest_version(args.current_version, entries)
    if args.audience == "json":
        text = render_json(entries, version, args.date)
    else:
        text = render_markdown(entries, args.audience, version, args.date)
    write_output(text, args.out, args.prepend, args.write)

    counts = {}
    for e in entries:
        counts[e["category"]] = counts.get(e["category"], 0) + 1
    flags = [(e, f) for e in entries for f in e["flags"]]
    print(f"\ncommits: {len(commits)}  included: {len(entries)}  by category: {counts}", file=sys.stderr)
    if args.current_version:
        print(f"suggested next version from {args.current_version}: {suggest_version(args.current_version, entries)}",
              file=sys.stderr)
    nonconv = sum(1 for e in entries if not e["conventional"])
    print(f"non-conventional subjects: {nonconv}", file=sys.stderr)
    for e, f in flags:
        print(f"FLAG {e['sha']}: {f}", file=sys.stderr)
    return 1 if (args.check and flags) else 0


if __name__ == "__main__":
    sys.exit(main())
