#!/usr/bin/env python3
"""Validate MQTT topic names and filters, and show which filters match which topics.

Implements the MQTT 3.1.1 / 5.0 matching rules, including:
  - '+' matches exactly one level, '#' matches the parent level and everything below
  - filters starting with a wildcard do not match topics starting with '$'
  - '$share/<group>/<filter>' shared subscriptions are matched on <filter>

Usage:
  python3 topic_check.py validate 'site/+/telemetry/#' 'site/dev-01/telemetry/temp'
  python3 topic_check.py match -f 'site/+/telemetry/#' -f '#' -t 'site/a/telemetry/t' -t '$SYS/x'
  python3 topic_check.py match -f ... --topics-file observed_topics.txt

Exit code 0 if every input is valid, 1 if any is invalid, 2 on usage errors.
Lint warnings (leading slash, spaces, uppercase mix, deep trees) do not fail the run.
"""
import argparse
import sys

MAX_TOPIC_BYTES = 65535


def validate(s, is_filter):
    errors, warnings = [], []
    if not s:
        return ["empty string"], warnings
    if len(s.encode("utf-8")) > MAX_TOPIC_BYTES:
        errors.append("longer than 65535 bytes")
    if "\x00" in s:
        errors.append("contains NUL")
    target = s
    if is_filter and s.startswith("$share/"):
        parts = s.split("/", 2)
        if len(parts) < 3 or not parts[1] or "+" in parts[1] or "#" in parts[1]:
            errors.append("shared subscription needs $share/<group>/<filter>")
            return errors, warnings
        target = parts[2]
    levels = target.split("/")
    for i, lvl in enumerate(levels):
        if not is_filter and ("+" in lvl or "#" in lvl):
            errors.append("wildcards are not allowed in topic names (publish)")
            break
        if is_filter:
            if "#" in lvl and (lvl != "#" or i != len(levels) - 1):
                errors.append("'#' must be the last level and occupy it alone")
            if "+" in lvl and lvl != "+":
                errors.append(f"'+' must occupy a whole level (level {i + 1}: {lvl!r})")
    if target.startswith("/"):
        warnings.append("leading '/' creates an empty first level")
    if target.endswith("/") and target != "/":
        warnings.append("trailing '/' creates an empty last level")
    if "//" in target:
        warnings.append("'//' creates an empty level")
    if " " in target:
        warnings.append("contains spaces")
    if len(levels) > 8:
        warnings.append(f"{len(levels)} levels; deep trees are hard to secure with ACLs")
    if is_filter and target == "#":
        warnings.append("subscribes to everything; only for debugging or bridges")
    mixed = any(c.isupper() for c in target) and any(c.islower() for c in target)
    if mixed and not target.startswith("$"):
        warnings.append("mixed case; topics are case-sensitive, prefer lowercase")
    return errors, warnings


def matches(flt, topic):
    if flt.startswith("$share/"):
        flt = flt.split("/", 2)[2]
    f_levels, t_levels = flt.split("/"), topic.split("/")
    if topic.startswith("$") and f_levels[0] in ("+", "#"):
        return False
    for i, f in enumerate(f_levels):
        if f == "#":
            return True
        if i >= len(t_levels):
            return False
        if f != "+" and f != t_levels[i]:
            return False
    return len(f_levels) == len(t_levels)


def looks_like_filter(s):
    return s.startswith("$share/") or "+" in s or "#" in s


def report(s, is_filter):
    errors, warnings = validate(s, is_filter)
    kind = "filter" if is_filter else "topic"
    status = "INVALID" if errors else "ok"
    print(f"{status:<8} {kind:<6} {s}")
    for e in errors:
        print(f"         error: {e}")
    for w in warnings:
        print(f"         warn:  {w}")
    return not errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="validate names and filters (filter if it has wildcards)")
    v.add_argument("items", nargs="+")
    m = sub.add_parser("match", help="match filters against topics")
    m.add_argument("-f", "--filter", action="append", default=[], required=True)
    m.add_argument("-t", "--topic", action="append", default=[])
    m.add_argument("--topics-file", help="one topic per line, e.g. captured with mosquitto_sub -v")
    args = ap.parse_args()

    ok = True
    if args.cmd == "validate":
        for s in args.items:
            ok &= report(s, looks_like_filter(s))
        return 0 if ok else 1

    topics = list(args.topic)
    if args.topics_file:
        with open(args.topics_file, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    topics.append(line.split(" ", 1)[0])  # tolerate 'topic payload' lines
    if not topics:
        print("error: give at least one -t or --topics-file", file=sys.stderr)
        return 2
    for f in args.filter:
        ok &= report(f, True)
    for t in topics:
        ok &= report(t, False)
    print()
    for f in args.filter:
        hits = [t for t in topics if matches(f, t)]
        print(f"{f}  ->  {len(hits)} of {len(topics)} topics")
        for t in hits:
            print(f"    {t}")
    unmatched = [t for t in topics if not any(matches(f, t) for f in args.filter)]
    if unmatched:
        print("\nnot covered by any filter:")
        for t in unmatched:
            print(f"    {t}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
