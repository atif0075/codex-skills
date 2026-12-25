#!/usr/bin/env python3
"""Measure time to first call (TTFC) and the onboarding funnel from developer events.

Input: CSV or JSON Lines with one event per row:
  account_id, event, timestamp[, environment][, status]
Recognised events (rename with --map old=new):
  signup         developer account created
  key_created    first API key (or OAuth client) issued
  request        an API request; with status, the first 2xx counts as the first successful call
  first_success  explicit first successful call (if you already compute it)
Timestamps: ISO 8601 (2026-10-28T12:00:00Z, offsets allowed) or Unix epoch seconds.

Output: funnel conversion (signup -> key -> first successful call) within --window-days,
median / p75 / p90 for each step, a weekly cohort table, and optionally a before/after
comparison split at --split DATE (signups before vs on/after).

Usage
  ttfc.py events.csv [--window-days 7] [--environment sandbox] [--split 2026-11-01]
                     [--map api_call=request] [--json out.json]
Read-only. Exit codes: 0 ok, 1 no usable signups, 2 input error. Standard library only.
"""
import argparse
import csv
import datetime as dt
import json
import sys


def parse_ts(value):
    v = str(value).strip()
    if not v:
        return None
    try:
        return dt.datetime.fromtimestamp(float(v), tz=dt.timezone.utc)
    except ValueError:
        pass
    v = v.replace("Z", "+00:00")
    try:
        t = dt.datetime.fromisoformat(v)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def load(path, mapping, env_filter):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        first = fh.read(1)
        fh.seek(0)
        if first in "[{":
            text = fh.read()
            try:
                data = json.loads(text)
                rows = data if isinstance(data, list) else [data]
            except json.JSONDecodeError:
                rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            rows = list(csv.DictReader(fh))
    events, skipped = [], 0
    for r in rows:
        ev = mapping.get(str(r.get("event", "")).strip(), str(r.get("event", "")).strip())
        ts = parse_ts(r.get("timestamp", ""))
        acct = str(r.get("account_id", "")).strip()
        if not acct or not ts or not ev:
            skipped += 1
            continue
        if env_filter and str(r.get("environment", "")).strip() not in ("", env_filter):
            continue
        events.append((acct, ev, ts, str(r.get("status", "")).strip()))
    return events, skipped


def per_account(events):
    acc = {}
    for acct, ev, ts, status in sorted(events, key=lambda e: e[2]):
        a = acc.setdefault(acct, {})
        if ev == "signup":
            a.setdefault("signup", ts)
        elif ev == "key_created":
            a.setdefault("key", ts)
        elif ev == "first_success":
            a.setdefault("success", ts)
        elif ev == "request":
            a.setdefault("first_request", ts)
            if status and status[:1] == "2":
                a.setdefault("success", ts)
            elif not status:
                a.setdefault("success", ts)
    return acc


def pct(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    k = (len(s) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def human(minutes):
    if minutes is None:
        return "-"
    if minutes < 60:
        return f"{minutes:.1f} min"
    if minutes < 48 * 60:
        return f"{minutes / 60:.1f} h"
    return f"{minutes / 1440:.1f} d"


def analyse(accounts, window_days):
    window = dt.timedelta(days=window_days)
    signups = {k: v for k, v in accounts.items() if "signup" in v}
    keyed, success, any_req = [], [], 0
    d_key, d_call, d_total = [], [], []
    for a in signups.values():
        s = a["signup"]
        k = a.get("key")
        c = a.get("success")
        if a.get("first_request") and a["first_request"] - s <= window:
            any_req += 1
        if k and k - s <= window:
            keyed.append(a)
            d_key.append((k - s).total_seconds() / 60)
        if c and c - s <= window:
            success.append(a)
            d_total.append((c - s).total_seconds() / 60)
            if k and c >= k:
                d_call.append((c - k).total_seconds() / 60)
    n = len(signups)
    return {
        "signups": n,
        "with_key": len(keyed),
        "with_any_request": any_req,
        "with_success": len(success),
        "conv_key_pct": round(len(keyed) / n * 100, 1) if n else None,
        "conv_success_pct": round(len(success) / n * 100, 1) if n else None,
        "signup_to_key": {p: pct(d_key, p) for p in (50, 75, 90)},
        "key_to_success": {p: pct(d_call, p) for p in (50, 75, 90)},
        "signup_to_success": {p: pct(d_total, p) for p in (50, 75, 90)},
    }


def print_block(title, r):
    print(f"### {title}\n")
    print(f"Signups: {r['signups']}  with key: {r['with_key']} ({r['conv_key_pct']}%)  "
          f"any request: {r['with_any_request']}  first successful call: {r['with_success']} ({r['conv_success_pct']}%)\n")
    print("| Step | Median | P75 | P90 |")
    print("|---|---:|---:|---:|")
    for label, key in (("Signup -> key", "signup_to_key"), ("Key -> first successful call", "key_to_success"),
                       ("Signup -> first successful call (TTFC)", "signup_to_success")):
        d = r[key]
        print(f"| {label} | {human(d[50])} | {human(d[75])} | {human(d[90])} |")
    print()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("events")
    ap.add_argument("--window-days", type=float, default=7)
    ap.add_argument("--environment", help="only count events from this environment (e.g. sandbox)")
    ap.add_argument("--split", help="YYYY-MM-DD: compare signups before vs on/after this date")
    ap.add_argument("--map", action="append", default=[], metavar="OLD=NEW")
    ap.add_argument("--json")
    args = ap.parse_args()

    mapping = {}
    for m in args.map:
        if "=" not in m:
            print(f"error: --map needs OLD=NEW, got {m!r}", file=sys.stderr)
            return 2
        old, new = m.split("=", 1)
        mapping[old] = new
    try:
        events, skipped = load(args.events, mapping, args.environment)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    accounts = per_account(events)
    if not any("signup" in a for a in accounts.values()):
        print("no signup events found; check event names or use --map", file=sys.stderr)
        return 1

    print(f"## Time to first call\n\nEvents: {len(events)} (skipped malformed: {skipped})  "
          f"window: {args.window_days:g} days  environment: {args.environment or 'all'}\n")
    overall = analyse(accounts, args.window_days)
    print_block("All signups", overall)

    out = {"overall": overall}
    if args.split:
        cut = parse_ts(args.split + "T00:00:00+00:00")
        before = {k: v for k, v in accounts.items() if "signup" in v and v["signup"] < cut}
        after = {k: v for k, v in accounts.items() if "signup" in v and v["signup"] >= cut}
        rb, ra = analyse(before, args.window_days), analyse(after, args.window_days)
        print_block(f"Before {args.split}", rb)
        print_block(f"On/after {args.split}", ra)
        out.update(before=rb, after=ra)
        latest = max((v["signup"] for v in after.values()), default=None)
        if latest and (dt.datetime.now(dt.timezone.utc) - latest) < dt.timedelta(days=args.window_days):
            print(f"Note: some 'after' signups are younger than the {args.window_days:g}-day window; "
                  "their conversion is not final yet.\n")

    weeks = {}
    for a in accounts.values():
        if "signup" not in a:
            continue
        y, w, _ = a["signup"].isocalendar()
        weeks.setdefault(f"{y}-W{w:02d}", {})[id(a)] = a
    print("### Weekly cohorts\n")
    print("| Signup week | Signups | Key % | First call % | Median TTFC |")
    print("|---|---:|---:|---:|---:|")
    cohort_out = {}
    for wk in sorted(weeks):
        r = analyse({str(k): v for k, v in weeks[wk].items()}, args.window_days)
        cohort_out[wk] = r
        print(f"| {wk} | {r['signups']} | {r['conv_key_pct']} | {r['conv_success_pct']} | {human(r['signup_to_success'][50])} |")
    print()
    out["cohorts"] = cohort_out
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
