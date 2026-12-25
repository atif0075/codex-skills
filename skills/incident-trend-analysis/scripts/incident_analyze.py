#!/usr/bin/env python3
"""incident_analyze.py - classify contributing factors and compute incident trend metrics.

Read-only inputs. Python 3.8+ standard library only. No network.

Subcommands:
  classify  --in incidents.jsonl --rules factor-rules.json --out classified.jsonl --review to-review.csv
            Proposes factors from keyword rules, marks them 'auto', writes a review CSV of
            auto/unknown incidents. Existing (human) factors are kept as-is.
  metrics   --in classified.jsonl --out metrics.json [--markdown metrics.md]
            MTTD/MTTR as median+p90 (not mean), counts and shares by factor/service/severity,
            monthly trend, repeat offenders, attributable downtime.

Durations are reported in minutes. Records missing the needed timestamps are excluded from
that metric and counted separately. Distributions are used because incident durations are
heavy-tailed; see references/metrics-and-pitfalls.md.

Exit codes: 0 ok, 2 usage/IO error.
"""
import argparse
import csv
import datetime as dt
import json
import statistics
import sys
from collections import defaultdict


def load(path):
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def parse_ts(s):
    if not s:
        return None
    s = s.strip().replace("Z", "+00:00")
    for fn in (dt.datetime.fromisoformat,):
        try:
            d = fn(s)
            if d.tzinfo is None:
                d = d.replace(tzinfo=dt.timezone.utc)
            return d
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%m/%d/%Y %H:%M", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(s, fmt).replace(tzinfo=dt.timezone.utc)
        except ValueError:
            pass
    return None


def minutes_between(a, b):
    da, db = parse_ts(a), parse_ts(b)
    if not da or not db:
        return None
    m = (db - da).total_seconds() / 60.0
    return m if m >= 0 else None


def dist(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return {"n": 0}
    vals.sort()
    return {
        "n": len(vals),
        "median": round(statistics.median(vals), 1),
        "p90": round(vals[min(len(vals) - 1, int(0.9 * len(vals)))], 1),
        "mean": round(statistics.fmean(vals), 1),
        "max": round(max(vals), 1),
        "sum": round(sum(vals), 1),
    }


def classify(args):
    rules = json.load(open(args.rules)) if args.rules else {}
    rules = {k: [w.lower() for w in v] for k, v in rules.items()}
    review = []
    n_auto = n_kept = n_unknown = 0
    with open(args.out, "w") as out:
        for r in load(args.inp):
            if r.get("contributing_factors"):
                n_kept += 1
                out.write(json.dumps(r) + "\n")
                continue
            text = (r.get("summary") or "") + " " + (r.get("title") or "")
            tl = text.lower()
            found = sorted({f for f, kws in rules.items() if any(k in tl for k in kws)})
            if found:
                r["contributing_factors"] = found
                r["_factor_source"] = "auto"
                n_auto += 1
                review.append((r.get("id"), ";".join(found), "auto", (r.get("summary") or "")[:160]))
            else:
                r["contributing_factors"] = ["unknown"]
                r["_factor_source"] = "auto"
                n_unknown += 1
                review.append((r.get("id"), "unknown", "unknown", (r.get("summary") or "")[:160]))
            out.write(json.dumps(r) + "\n")
    if args.review:
        with open(args.review, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["id", "proposed_factors", "status", "summary_excerpt"])
            w.writerows(review)
    print(f"classify: kept {n_kept} human-labeled, auto-labeled {n_auto}, unknown {n_unknown}. "
          f"Review {args.review} and correct before trusting factor metrics.", file=sys.stderr)
    return 0


def metrics(args):
    recs = load(args.inp)
    total = len(recs)
    missing_mttr = missing_mttd = 0
    by_factor = defaultdict(lambda: {"count": 0, "mttr": [], "mttd": []})
    by_service = defaultdict(lambda: {"count": 0, "mttr": []})
    by_sev = defaultdict(lambda: {"count": 0, "mttr": []})
    monthly = defaultdict(int)
    monthly_factor = defaultdict(lambda: defaultdict(int))
    all_mttr, all_mttd = [], []

    for r in recs:
        mttd = minutes_between(r.get("opened_at"), r.get("detected_at"))
        base = r.get("detected_at") or r.get("opened_at")
        mttr = minutes_between(base, r.get("resolved_at"))
        if mttr is None:
            missing_mttr += 1
        if mttd is None:
            missing_mttd += 1
        all_mttr.append(mttr)
        all_mttd.append(mttd)
        month = (parse_ts(r.get("opened_at")) or parse_ts(r.get("resolved_at")))
        mk = month.strftime("%Y-%m") if month else "unknown"
        monthly[mk] += 1
        factors = r.get("contributing_factors") or ["unknown"]
        for f in factors:
            by_factor[f]["count"] += 1
            by_factor[f]["mttr"].append(mttr)
            by_factor[f]["mttd"].append(mttd)
            monthly_factor[f][mk] += 1
        for s in (r.get("services") or ["unspecified"]):
            by_service[s]["count"] += 1
            by_service[s]["mttr"].append(mttr)
        sev = r.get("severity") or "UNKNOWN"
        by_sev[sev]["count"] += 1
        by_sev[sev]["mttr"].append(mttr)

    def pack(d, extra_mttd=False):
        out = {}
        for k, v in d.items():
            entry = {"count": v["count"], "share": round(v["count"] / total, 3) if total else 0,
                     "mttr_min": dist(v["mttr"])}
            if extra_mttd:
                entry["mttd_min"] = dist(v["mttd"])
            out[k] = entry
        return dict(sorted(out.items(), key=lambda kv: -kv[1]["count"]))

    result = {
        "total_incidents": total,
        "missing_mttr": missing_mttr, "missing_mttd": missing_mttd,
        "overall_mttr_min": dist(all_mttr), "overall_mttd_min": dist(all_mttd),
        "by_factor": pack(by_factor, extra_mttd=True),
        "by_service": pack(by_service),
        "by_severity": pack(by_sev),
        "monthly": dict(sorted(monthly.items())),
        "repeat_offender_services": [
            {"service": k, "count": v["count"]}
            for k, v in sorted(by_service.items(), key=lambda kv: -kv[1]["count"])[:10]],
        "top_factors_by_downtime": sorted(
            ({"factor": k, "attributable_minutes": dist(v["mttr"]).get("sum", 0), "count": v["count"]}
             for k, v in by_factor.items()),
            key=lambda x: -x["attributable_minutes"])[:10],
    }
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(result, fh, indent=2)
    if args.markdown:
        with open(args.markdown, "w") as fh:
            fh.write(to_md(result))
    print(f"metrics: {total} incidents; overall MTTR median "
          f"{result['overall_mttr_min'].get('median','?')} min, p90 "
          f"{result['overall_mttr_min'].get('p90','?')} min; "
          f"{missing_mttr} missing MTTR, {missing_mttd} missing MTTD", file=sys.stderr)
    if not args.out and not args.markdown:
        print(to_md(result))
    return 0


def to_md(r):
    o = ["# Incident trend metrics", "",
         f"Total incidents: {r['total_incidents']}  (missing MTTR: {r['missing_mttr']}, "
         f"missing MTTD: {r['missing_mttd']})", "",
         f"Overall MTTR (min): median {r['overall_mttr_min'].get('median')}, "
         f"p90 {r['overall_mttr_min'].get('p90')}, max {r['overall_mttr_min'].get('max')} "
         f"(mean {r['overall_mttr_min'].get('mean')} shown for contrast; prefer median/p90)", ""]
    o += ["## By contributing factor", "",
          "| Factor | Count | Share | MTTR median | MTTR p90 | MTTD median | Downtime (min) |",
          "|---|---|---|---|---|---|---|"]
    for k, v in r["by_factor"].items():
        m, d = v["mttr_min"], v.get("mttd_min", {})
        lown = " (low-n)" if v["count"] < 5 else ""
        o.append(f"| {k}{lown} | {v['count']} | {v['share']:.0%} | {m.get('median','-')} | "
                 f"{m.get('p90','-')} | {d.get('median','-')} | {m.get('sum','-')} |")
    o += ["", "## Repeat-offender services", "", "| Service | Incidents |", "|---|---|"]
    for s in r["repeat_offender_services"]:
        o.append(f"| {s['service']} | {s['count']} |")
    o += ["", "## By severity", "", "| Severity | Count | MTTR median | MTTR p90 |", "|---|---|---|---|"]
    for k, v in r["by_severity"].items():
        o.append(f"| {k} | {v['count']} | {v['mttr_min'].get('median','-')} | {v['mttr_min'].get('p90','-')} |")
    o += ["", "## Monthly trend", "", "| Month | Incidents |", "|---|---|"]
    for m, c in r["monthly"].items():
        o.append(f"| {m} | {c} |")
    o += ["", "## Factors by attributable downtime", "", "| Factor | Downtime (min) | Count |", "|---|---|---|"]
    for f in r["top_factors_by_downtime"]:
        o.append(f"| {f['factor']} | {f['attributable_minutes']} | {f['count']} |")
    o += ["", "_Categories with fewer than 5 incidents are flagged low-n; treat as anecdotes, "
          "not trends. MTTR here uses detected_at (or opened_at) to resolved_at._"]
    return "\n".join(o) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("classify")
    c.add_argument("--in", dest="inp", required=True)
    c.add_argument("--rules")
    c.add_argument("--out", required=True)
    c.add_argument("--review")
    m = sub.add_parser("metrics")
    m.add_argument("--in", dest="inp", required=True)
    m.add_argument("--out")
    m.add_argument("--markdown")
    args = ap.parse_args()
    try:
        if args.cmd == "classify":
            return classify(args)
        if args.cmd == "metrics":
            return metrics(args)
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    ap.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
