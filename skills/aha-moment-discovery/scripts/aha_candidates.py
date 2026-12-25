#!/usr/bin/env python3
"""Rank candidate activation behaviours by how well they predict retention.

Stdlib only. Reads two CSVs:

  users.csv   user_id, signup_at [, any segment columns such as channel or plan]
  events.csv  user_id, event, timestamp

For every event (and the synthetic behaviour "__active_days__" = distinct active
days) and every threshold N, a user "did the behaviour" if they performed it at
least N times within --window-days of signup. A user is "retained" if they had
any qualifying event in [--ret-start, --ret-end) days after signup.

Reported per candidate:
  coverage        share of the cohort that did the behaviour
  ret_did/ret_not retention rate of doers vs non-doers (Wilson 95% CI on ret_did)
  lift            ret_did / ret_not (crude risk ratio)
  adj_lift        Mantel-Haenszel risk ratio stratified by early-activity tercile
                  (and --segment columns if given). This is the confounder check:
                  does the behaviour predict retention beyond "was active at all"?
  precision       P(retained | did)
  recall          P(did | retained)
  overlap         |did AND retained| / |did OR retained|  (Jaccard)

Users whose retention window has not fully elapsed by --as-of are excluded
(right-censoring), which is the most common way these analyses lie.

Exit codes: 0 ok, 1 bad input, 2 too few eligible users.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone


def parse_ts(value: str) -> datetime:
    v = value.strip()
    if not v:
        raise ValueError("empty timestamp")
    if v.isdigit():  # epoch seconds or millis
        n = int(v)
        if n > 10**11:
            n //= 1000
        return datetime.fromtimestamp(n, tz=timezone.utc)
    v = v.replace("Z", "+00:00")
    if "T" not in v and " " in v:
        v = v.replace(" ", "T", 1)
    dt = datetime.fromisoformat(v)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def mh_risk_ratio(strata: dict) -> float | None:
    """strata: key -> [a, n1, c, n0] (retained doers, doers, retained non-doers, non-doers)."""
    num = den = 0.0
    for a, n1, c, n0 in strata.values():
        total = n1 + n0
        if n1 == 0 or n0 == 0 or total == 0:
            continue  # stratum carries no comparison
        num += a * n0 / total
        den += c * n1 / total
    if den == 0:
        return None
    return num / den


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--users", required=True, help="users CSV with user_id, signup_at")
    ap.add_argument("--events", required=True, help="events CSV with user_id, event, timestamp")
    ap.add_argument("--window-days", type=float, default=7, help="activation window after signup (default 7)")
    ap.add_argument("--ret-start", type=float, default=28, help="retention window start, days after signup (default 28)")
    ap.add_argument("--ret-end", type=float, default=35, help="retention window end, days after signup (default 35)")
    ap.add_argument("--ret-events", default="", help="comma list of events that count as 'retained' activity (default: any event)")
    ap.add_argument("--exclude", default="", help="comma list of events not to test as candidates (e.g. page_viewed,session_started)")
    ap.add_argument("--thresholds", default="1,2,3,5,10", help="comma list of minimum counts to test (default 1,2,3,5,10)")
    ap.add_argument("--segment", action="append", default=[], help="users.csv column to stratify on (repeatable), e.g. channel")
    ap.add_argument("--as-of", default="", help="data cut-off timestamp; default = latest event timestamp")
    ap.add_argument("--min-doers", type=int, default=30, help="hide candidates with fewer doers or non-doers than this (default 30)")
    ap.add_argument("--top", type=int, default=25, help="rows to print (default 25)")
    ap.add_argument("--csv-out", default="", help="write all rows to this CSV")
    ap.add_argument("--json-out", default="", help="write summary JSON (cohort + top rows) here")
    args = ap.parse_args()

    thresholds = sorted({int(x) for x in args.thresholds.split(",") if x.strip()})
    exclude = {x.strip() for x in args.exclude.split(",") if x.strip()}
    ret_events = {x.strip() for x in args.ret_events.split(",") if x.strip()}

    users: dict[str, dict] = {}
    try:
        with open(args.users, newline="", encoding="utf-8") as fh:
            r = csv.DictReader(fh)
            missing = {"user_id", "signup_at"} - set(r.fieldnames or [])
            if missing:
                print(f"users CSV missing columns: {sorted(missing)}", file=sys.stderr)
                return 1
            for seg in args.segment:
                if seg not in (r.fieldnames or []):
                    print(f"segment column '{seg}' not in users CSV", file=sys.stderr)
                    return 1
            for row in r:
                users[row["user_id"]] = {
                    "signup": parse_ts(row["signup_at"]),
                    "seg": tuple(row.get(s, "") for s in args.segment),
                }
    except (OSError, ValueError) as exc:
        print(f"cannot read users: {exc}", file=sys.stderr)
        return 1

    win = timedelta(days=args.window_days)
    r0, r1 = timedelta(days=args.ret_start), timedelta(days=args.ret_end)
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    active_days: dict[str, set] = defaultdict(set)
    early_total: dict[str, int] = defaultdict(int)
    retained: set[str] = set()
    latest = None
    bad_rows = 0
    try:
        with open(args.events, newline="", encoding="utf-8") as fh:
            r = csv.DictReader(fh)
            missing = {"user_id", "event", "timestamp"} - set(r.fieldnames or [])
            if missing:
                print(f"events CSV missing columns: {sorted(missing)}", file=sys.stderr)
                return 1
            for row in r:
                u = users.get(row["user_id"])
                if u is None:
                    continue
                try:
                    ts = parse_ts(row["timestamp"])
                except ValueError:
                    bad_rows += 1
                    continue
                latest = ts if latest is None or ts > latest else latest
                age = ts - u["signup"]
                ev = row["event"]
                if timedelta(0) <= age < win:
                    early_total[row["user_id"]] += 1
                    active_days[row["user_id"]].add(int(age.total_seconds() // 86400))
                    if ev not in exclude:
                        counts[row["user_id"]][ev] += 1
                if r0 <= age < r1 and (not ret_events or ev in ret_events):
                    retained.add(row["user_id"])
    except OSError as exc:
        print(f"cannot read events: {exc}", file=sys.stderr)
        return 1

    as_of = parse_ts(args.as_of) if args.as_of else latest
    if as_of is None:
        print("no events matched any user", file=sys.stderr)
        return 2
    eligible = [uid for uid, u in users.items() if u["signup"] + r1 <= as_of]
    censored = len(users) - len(eligible)
    if len(eligible) < 2 * args.min_doers:
        print(f"only {len(eligible)} users have a complete retention window by {as_of.isoformat()}; "
              f"need at least {2 * args.min_doers}", file=sys.stderr)
        return 2

    # Activity terciles on early event volume: the main confounder ("active users retain").
    vols = sorted(early_total.get(uid, 0) for uid in eligible)
    t1, t2 = vols[len(vols) // 3], vols[2 * len(vols) // 3]

    def stratum(uid: str) -> tuple:
        v = early_total.get(uid, 0)
        band = 0 if v <= t1 else (1 if v <= t2 else 2)
        return (band,) + users[uid]["seg"]

    for uid in eligible:
        counts[uid]["__active_days__"] = len(active_days.get(uid, ()))

    candidates = sorted({ev for uid in eligible for ev in counts[uid]})
    n_all = len(eligible)
    n_ret = sum(1 for uid in eligible if uid in retained)
    rows = []
    for ev in candidates:
        for th in thresholds:
            a = n1 = c = n0 = 0
            strata: dict = defaultdict(lambda: [0, 0, 0, 0])
            for uid in eligible:
                did = counts[uid].get(ev, 0) >= th
                ret = uid in retained
                s = strata[stratum(uid)]
                if did:
                    n1 += 1; s[1] += 1
                    if ret:
                        a += 1; s[0] += 1
                else:
                    n0 += 1; s[3] += 1
                    if ret:
                        c += 1; s[2] += 1
            if n1 < args.min_doers or n0 < args.min_doers:
                continue
            ret_did, ret_not = a / n1, c / n0
            lo, hi = wilson(a, n1)
            adj = mh_risk_ratio(strata)
            union = n1 + n_ret - a
            rows.append({
                "behaviour": ev, "threshold": th, "doers": n1, "coverage": round(n1 / n_all, 4),
                "ret_did": round(ret_did, 4), "ret_did_ci": f"{lo:.3f}-{hi:.3f}", "ret_not": round(ret_not, 4),
                "lift": round(ret_did / ret_not, 3) if ret_not else None,
                "adj_lift": round(adj, 3) if adj is not None else None,
                "precision": round(ret_did, 4), "recall": round(a / n_ret, 4) if n_ret else 0.0,
                "overlap": round(a / union, 4) if union else 0.0,
            })

    rows.sort(key=lambda x: (((x["adj_lift"] or 0) > 1.1), x["overlap"]), reverse=True)

    base = n_ret / n_all
    print(f"# Aha candidate scan\n")
    print(f"cohort users with complete window: {n_all} (excluded as censored: {censored}; bad event rows: {bad_rows})")
    print(f"as-of: {as_of.isoformat()}  activation window: {args.window_days}d  retention window: "
          f"[{args.ret_start}, {args.ret_end})d  baseline retention: {base:.3f}")
    print(f"activity tercile cut points (early events): <= {t1}, <= {t2}, > {t2}"
          + (f"; extra strata: {', '.join(args.segment)}" if args.segment else "") + "\n")
    hdr = ["behaviour", "threshold", "doers", "coverage", "ret_did", "ret_did_ci", "ret_not", "lift", "adj_lift", "recall", "overlap"]
    print("| " + " | ".join(hdr) + " |")
    print("|" + "---|" * len(hdr))
    for row in rows[: args.top]:
        print("| " + " | ".join(str(row[h]) for h in hdr) + " |")
    if not rows:
        print("(no candidate passed --min-doers; lower it or widen the cohort)")
    print("\nRead: rank is adj_lift > 1.1 first, then overlap. A big lift with adj_lift near 1.0 means the "
          "behaviour is a proxy for general activity, not a lever.")

    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else hdr)
            w.writeheader()
            w.writerows(rows)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"as_of": as_of.isoformat(), "eligible_users": n_all, "censored": censored,
                       "baseline_retention": round(base, 4), "window_days": args.window_days,
                       "retention_window": [args.ret_start, args.ret_end], "top": rows[: args.top]}, fh, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
