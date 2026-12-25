#!/usr/bin/env python3
"""Aggregate API access logs by consumer and API version.

Reads JSON-lines, CSV, or nginx/Apache "combined" access logs (optionally .gz) and
reports, for a target (deprecated) version, who is still calling it: request counts,
share, first/last seen, endpoints and error rate. Also prints the overall version split.

Read-only: never modifies inputs. Python 3.8+ stdlib only.

Exit codes: 0 ok, 1 no matching records, 2 usage or input error.

Examples:
  consumer_traffic.py --format jsonl --consumer-field api_key_id --path-field path \
      --time-field timestamp --status-field status --target-version v1 logs/*.jsonl.gz
  consumer_traffic.py --format combined --consumer-from ua --target-version v1 access.log
"""
import argparse
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

COMBINED_RE = re.compile(
    r'^(?P<ip>\S+) \S+ (?P<user>\S+) \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+)[^"]*" '
    r'(?P<status>\d{3}) \S+(?: "(?P<referer>[^"]*)" "(?P<ua>[^"]*)")?'
)
ID_SEGMENT_RES = [
    re.compile(r"^\d+$"),
    re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"),
    re.compile(r"^[0-9a-fA-F]{16,}$"),
    re.compile(r"^[A-Za-z0-9_-]{20,}$"),
]


def open_any(path):
    if path == "-":
        return sys.stdin
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def parse_time(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        if v > 1e12:  # milliseconds
            v /= 1000.0
        return datetime.fromtimestamp(v, tz=timezone.utc)
    s = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return parse_time(float(s))
    for fmt in ("%d/%b/%Y:%H:%M:%S %z",):
        try:
            return datetime.strptime(s, fmt).astimezone(timezone.utc)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def normalise_path(path):
    path = path.split("?", 1)[0].split("#", 1)[0]
    parts = []
    for seg in path.split("/"):
        if seg and any(r.match(seg) for r in ID_SEGMENT_RES) and not re.fullmatch(r"v\d+(\.\d+)?", seg):
            parts.append("{id}")
        else:
            parts.append(seg)
    return "/".join(parts) or "/"


def get_field(rec, dotted):
    cur = rec
    for key in dotted.split("."):
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return None
    return cur


def iter_records(args):
    for path in args.files:
        try:
            fh = open_any(path)
        except OSError as e:
            print(f"error: cannot open {path}: {e}", file=sys.stderr)
            sys.exit(2)
        with fh:
            if args.format == "csv":
                for row in csv.DictReader(fh):
                    yield row
            elif args.format == "jsonl":
                for n, line in enumerate(fh, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        args._bad += 1
            else:
                for line in fh:
                    m = COMBINED_RE.match(line)
                    if not m:
                        args._bad += 1
                        continue
                    yield m.groupdict()


def extract(rec, args, version_re):
    if args.format == "combined":
        path, status, ts = rec["path"], rec["status"], rec["time"]
        if args.consumer_from == "ua":
            consumer = rec.get("ua") or "unknown-ua"
        elif args.consumer_from == "user":
            consumer = rec.get("user") if rec.get("user") not in (None, "-") else "anonymous"
        else:
            consumer = rec["ip"]
        version = None
    else:
        path = get_field(rec, args.path_field)
        consumer = get_field(rec, args.consumer_field) if args.consumer_field else None
        status = get_field(rec, args.status_field) if args.status_field else None
        ts = get_field(rec, args.time_field) if args.time_field else None
        version = get_field(rec, args.version_field) if args.version_field else None
        if consumer in (None, "", "-"):
            consumer = "anonymous"
    if path is None:
        return None
    path = str(path)
    if not version:
        m = version_re.search(path)
        version = m.group(1) if m else args.default_version
    try:
        status = int(status) if status not in (None, "") else None
    except (TypeError, ValueError):
        status = None
    return str(consumer), str(version), normalise_path(path), status, parse_time(ts)


def fmt_dt(dt):
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", help="log files (.gz ok); '-' for stdin")
    p.add_argument("--format", choices=["jsonl", "csv", "combined"], default="jsonl")
    p.add_argument("--consumer-field", default="consumer_id", help="dotted field for consumer id (jsonl/csv)")
    p.add_argument("--path-field", default="path")
    p.add_argument("--time-field", default="timestamp")
    p.add_argument("--status-field", default="status")
    p.add_argument("--version-field", default=None, help="field holding the version; else parsed from path")
    p.add_argument("--version-regex", default=r"^/(v\d+(?:\.\d+)?)(?:/|$)",
                   help="regex with one group to pull version from path (default: leading /vN/)")
    p.add_argument("--default-version", default="unversioned", help="label when no version found")
    p.add_argument("--consumer-from", choices=["ip", "ua", "user"], default="ip",
                   help="identity source for combined logs (approximate)")
    p.add_argument("--target-version", required=True, help="the version being retired, e.g. v1")
    p.add_argument("--since", help="ignore records before this ISO date")
    p.add_argument("--top-endpoints", type=int, default=3)
    p.add_argument("--limit", type=int, default=50, help="rows in printed table")
    p.add_argument("--csv", help="write full per-consumer table to this CSV path")
    p.add_argument("--markdown", help="write the printed report to this markdown path")
    args = p.parse_args()
    args._bad = 0

    try:
        version_re = re.compile(args.version_regex)
    except re.error as e:
        print(f"error: bad --version-regex: {e}", file=sys.stderr)
        return 2
    since = parse_time(args.since) if args.since else None

    by_version = Counter()
    stats = defaultdict(lambda: {"n": 0, "err": 0, "first": None, "last": None, "eps": Counter()})
    total = 0
    for rec in iter_records(args):
        row = extract(rec, args, version_re)
        if row is None:
            args._bad += 1
            continue
        consumer, version, ep, status, ts = row
        if since and ts and ts < since:
            continue
        total += 1
        by_version[version] += 1
        if version != args.target_version:
            continue
        s = stats[consumer]
        s["n"] += 1
        if status is not None and status >= 500:
            s["err"] += 1
        if ts:
            s["first"] = ts if s["first"] is None or ts < s["first"] else s["first"]
            s["last"] = ts if s["last"] is None or ts > s["last"] else s["last"]
        s["eps"][ep] += 1

    out = []
    w = out.append
    w(f"# Consumer traffic for {args.target_version}\n")
    w(f"Records parsed: {total}  (unparseable lines skipped: {args._bad})\n")
    w("## Version split\n")
    w("| version | requests | share % |")
    w("|---|---:|---:|")
    for v, n in by_version.most_common():
        w(f"| {v} | {n} | {100.0 * n / total:.2f} |" if total else f"| {v} | {n} | 0 |")
    target_total = sum(s["n"] for s in stats.values())
    w("")
    w(f"## Consumers on {args.target_version}: {len(stats)} consumers, {target_total} requests\n")
    if not stats:
        print("\n".join(out))
        print(f"no requests matched target version {args.target_version!r}", file=sys.stderr)
        return 1
    rows = []
    cum = 0
    for consumer, s in sorted(stats.items(), key=lambda kv: -kv[1]["n"]):
        cum += s["n"]
        rows.append({
            "consumer": consumer,
            "requests": s["n"],
            "share_pct": round(100.0 * s["n"] / target_total, 2),
            "cumulative_pct": round(100.0 * cum / target_total, 2),
            "first_seen": fmt_dt(s["first"]),
            "last_seen": fmt_dt(s["last"]),
            "endpoints": len(s["eps"]),
            "error_pct": round(100.0 * s["err"] / s["n"], 2),
            "top_endpoints": "; ".join(f"{e} ({c})" for e, c in s["eps"].most_common(args.top_endpoints)),
        })
    w("| consumer | requests | share % | cum % | first seen | last seen | endpoints | 5xx % | top endpoints |")
    w("|---|---:|---:|---:|---|---|---:|---:|---|")
    for r in rows[: args.limit]:
        w(f"| {r['consumer']} | {r['requests']} | {r['share_pct']} | {r['cumulative_pct']} | {r['first_seen']} "
          f"| {r['last_seen']} | {r['endpoints']} | {r['error_pct']} | {r['top_endpoints']} |")
    if len(rows) > args.limit:
        w(f"\n({len(rows) - args.limit} more consumers in the CSV)")
    top80 = next((i + 1 for i, r in enumerate(rows) if r["cumulative_pct"] >= 80.0), len(rows))
    w(f"\nConsumers covering 80% of {args.target_version} traffic: {top80}")
    text = "\n".join(out)
    print(text)

    try:
        if args.csv:
            with open(args.csv, "w", newline="", encoding="utf-8") as f:
                cw = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                cw.writeheader()
                cw.writerows(rows)
        if args.markdown:
            with open(args.markdown, "w", encoding="utf-8") as f:
                f.write(text + "\n")
    except OSError as e:
        print(f"error: cannot write output: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
