#!/usr/bin/env python3
"""new_adr.py - create the next numbered ADR in MADR format and refresh the index.

Stdlib only. Writes files only without --dry-run.

  new_adr.py "Use PostgreSQL as the primary datastore" \
      --dir docs/decisions --status accepted --date 2019-03-14 \
      --backfilled --evidence "a1b2c3d4 (first migration)" --evidence "PR #212" \
      --decision-makers "platform team"

Creates docs/decisions/NNNN-use-postgresql-as-the-primary-datastore.md from the
built-in MADR 4 template (identical in structure to the skill's templates/adr.md),
and rewrites docs/decisions/README.md with a table of all ADRs (number, title,
status, date) parsed from their front matter.

  new_adr.py --reindex --dir docs/decisions     # only rebuild the index

Exit codes: 0 ok, 1 refused (exists / bad status), 2 bad input.
"""
import argparse
import datetime as dt
import os
import re
import sys

STATUSES = ["proposed", "accepted", "rejected", "deprecated", "superseded"]
BUILTIN = """---
status: {status}
date: {date}
decision-makers: {decision_makers}
consulted: {consulted}
informed: {informed}
---

# {title}

{backfill_note}## Context and Problem Statement

{{Describe the context and the problem in two to three sentences. For a backfilled ADR, describe the situation as it was at the time of the decision.}}

## Decision Drivers

* {{driver 1}}
* {{driver 2}}

## Considered Options

* {{option 1, the chosen one}}
* {{option 2}}
* {{option 3}}

## Decision Outcome

Chosen option: "{{option 1}}", because {{justification}}.

### Consequences

* Good, because {{positive consequence}}
* Bad, because {{negative consequence}}

### Confirmation

{{How compliance with this decision is confirmed today: a lint rule, a test, a review checklist, an architecture fitness function.}}

## Pros and Cons of the Options

### {{option 1}}

* Good, because {{argument}}
* Bad, because {{argument}}

### {{option 2}}

* Good, because {{argument}}
* Bad, because {{argument}}

## More Information

{evidence}
"""


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("title", nargs="?")
    p.add_argument("--dir", default="docs/decisions")
    p.add_argument("--status", default="proposed")
    p.add_argument("--date", default=dt.date.today().isoformat())
    p.add_argument("--decision-makers", default="{list}")
    p.add_argument("--consulted", default="{list}")
    p.add_argument("--informed", default="{list}")
    p.add_argument("--backfilled", action="store_true", help="add the retroactive-record note")
    p.add_argument("--evidence", action="append", default=[], help="commit/PR/file evidence (repeatable)")
    p.add_argument("--supersedes", help="number of the ADR this one supersedes (marks the old one)")
    p.add_argument("--reindex", action="store_true", help="only rebuild README.md index")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def slugify(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return s[:60].rstrip("-")


def existing(d):
    out = []
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        m = re.match(r"^(\d{4})-.+\.md$", f)
        if m:
            out.append((int(m.group(1)), f))
    return out


def front(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    fm = {}
    if text.startswith("---"):
        for line in text[3:text.find("\n---", 3)].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip()
    m = re.search(r"^# (.+)$", text, re.M)
    fm["title"] = m.group(1).strip() if m else "?"
    return fm, text


def index(d, dry):
    rows = ["# Architecture Decision Records", "",
            "Format: [MADR](https://adr.github.io/madr/). Create a new one with `scripts/new_adr.py \"Title\"`.", "",
            "| # | Title | Status | Date |", "|---|---|---|---|"]
    for n, f in existing(d):
        fm, _ = front(os.path.join(d, f))
        rows.append(f"| {n:04d} | [{fm['title']}]({f}) | {fm.get('status', '?')} | {fm.get('date', '?')} |")
    text = "\n".join(rows) + "\n"
    target = os.path.join(d, "README.md")
    if dry:
        print(f"[dry-run] would write {target}:\n{text}")
    else:
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"updated {target}")


def main():
    a = parse_args()
    if a.reindex:
        if not os.path.isdir(a.dir):
            print(f"error: {a.dir} not found", file=sys.stderr)
            return 2
        index(a.dir, a.dry_run)
        return 0
    if not a.title:
        print("error: title required", file=sys.stderr)
        return 2
    if a.status.split()[0] not in STATUSES:
        print(f"error: status must start with one of {STATUSES}", file=sys.stderr)
        return 1
    try:
        dt.date.fromisoformat(a.date)
    except ValueError:
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    nums = existing(a.dir)
    n = (nums[-1][0] + 1) if nums else 1
    slug = slugify(a.title)
    if any(f.split("-", 1)[1] == f"{slug}.md" for _, f in nums):
        print(f"error: an ADR with slug {slug} already exists", file=sys.stderr)
        return 1
    path = os.path.join(a.dir, f"{n:04d}-{slug}.md")
    note = ""
    if a.backfilled:
        note = (f"> Recorded retroactively on {dt.date.today().isoformat()}. The decision was made around "
                f"{a.date}; context and options are reconstructed from the evidence listed under More Information "
                f"and from interviews, and may be incomplete.\n\n")
    ev = "\n".join(f"* Evidence: {e}" for e in a.evidence) or "{links to commits, PRs, issues, docs}"
    if a.supersedes:
        ev += f"\n* Supersedes ADR-{int(a.supersedes):04d}"
    text = BUILTIN.format(status=a.status, date=a.date, decision_makers=a.decision_makers, consulted=a.consulted,
                          informed=a.informed, title=a.title, backfill_note=note, evidence=ev)
    if a.dry_run:
        print(f"[dry-run] would create {path}:\n{text}")
    else:
        os.makedirs(a.dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"created {path}")
    if a.supersedes:
        old = [f for k, f in nums if k == int(a.supersedes)]
        if not old:
            print(f"warn: ADR {a.supersedes} not found; not marked superseded", file=sys.stderr)
        else:
            op = os.path.join(a.dir, old[0])
            _, otext = front(op)
            new_text = re.sub(r"^status: .*$", f"status: superseded by ADR-{n:04d}", otext, count=1, flags=re.M)
            if a.dry_run:
                print(f"[dry-run] would mark {op} superseded by ADR-{n:04d}")
            else:
                with open(op, "w", encoding="utf-8") as fh:
                    fh.write(new_text)
                print(f"marked {op} superseded")
    if os.path.isdir(a.dir) or not a.dry_run:
        index(a.dir, a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
