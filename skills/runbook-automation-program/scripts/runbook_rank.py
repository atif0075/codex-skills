#!/usr/bin/env python3
"""runbook_rank.py - rank runbooks by automation value/risk, and compute a toil ledger.

Read-only, no network. Python 3.8+ standard library only.

Rank mode:
  python3 runbook_rank.py --runbooks runbooks.csv --pages page-counts.csv --out ranked.csv
    runbooks.csv : id,title,trigger,steps,manual_minutes,destructive,link
    page-counts.csv : trigger,count_30d
  Emits ranked.csv with value score and risk, highest-value-lowest-risk first.

Ledger mode:
  python3 runbook_rank.py --toil-ledger ranked.csv --automated automated.csv --out ledger.md
    automated.csv : id,status(measured|estimated),occurrences,minutes_saved_each[,note]
  Emits a Markdown toil ledger separating measured from estimated savings.

Exit codes: 0 ok, 2 usage/IO error.
"""
import argparse
import csv
import sys


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def rank(runbooks_path, pages_path, out_path):
    pages = {}
    if pages_path:
        with open(pages_path, newline="") as fh:
            for row in csv.DictReader(fh):
                pages[row["trigger"].strip()] = _num(row.get("count_30d"))
    rows = []
    with open(runbooks_path, newline="") as fh:
        for r in csv.DictReader(fh):
            freq = pages.get((r.get("trigger") or "").strip(), _num(r.get("count_30d")))
            manual = _num(r.get("manual_minutes"))
            destructive = (r.get("destructive") or "").strip().lower() in ("yes", "true", "1")
            value = freq * manual
            risk = []
            if destructive:
                risk.append("destructive")
            if not r.get("link"):
                risk.append("no-runbook-link")
            if _num(r.get("steps")) == 0:
                risk.append("steps-unknown")
            rows.append({
                "id": r.get("id", ""), "title": r.get("title", ""), "trigger": r.get("trigger", ""),
                "freq_30d": freq, "manual_minutes": manual,
                "value_score": round(value, 1),
                "toil_minutes_30d": round(freq * manual, 1),
                "risk": ";".join(risk) or "low",
                "risk_rank": len(risk),
                "link": r.get("link", ""),
            })
    # high value first; within similar value, fewer risk flags first
    rows.sort(key=lambda x: (-x["value_score"], x["risk_rank"]))
    fields = ["id", "title", "trigger", "freq_30d", "manual_minutes", "value_score",
              "toil_minutes_30d", "risk", "risk_rank", "link"]
    _write_csv(out_path, fields, rows)
    total = sum(r["toil_minutes_30d"] for r in rows)
    print(f"ranked {len(rows)} runbooks; total addressable toil ~{total/60:.1f} h / 30d "
          f"(est from inputs). Top: " + ", ".join(r["id"] for r in rows[:3]), file=sys.stderr)
    return rows


def ledger(ranked_path, automated_path, out_path):
    auto = {}
    with open(automated_path, newline="") as fh:
        for r in csv.DictReader(fh):
            auto[r["id"]] = r
    titles = {}
    if ranked_path:
        with open(ranked_path, newline="") as fh:
            for r in csv.DictReader(fh):
                titles[r["id"]] = r.get("title", "")
    measured_h = estimated_h = 0.0
    lines = ["# Toil-reduction ledger", "",
             "| Runbook | Basis | Occurrences (30d) | Min saved each | Toil removed (h/30d) | Note |",
             "|---|---|---|---|---|---|"]
    for rid, r in auto.items():
        occ = _num(r.get("occurrences"))
        each = _num(r.get("minutes_saved_each"))
        hours = occ * each / 60.0
        basis = (r.get("status") or "estimated").strip().lower()
        if basis == "measured":
            measured_h += hours
        else:
            estimated_h += hours
        lines.append(f"| {titles.get(rid, rid)} | {basis} | {occ:g} | {each:g} | "
                     f"{hours:.1f} | {r.get('note', '')} |")
    lines += ["", f"**Measured toil removed:** {measured_h:.1f} h / 30 days",
              f"**Estimated toil removed:** {estimated_h:.1f} h / 30 days (estimates based on the "
              f"stated occurrences and durations; re-measure after a quarter in production).", ""]
    text = "\n".join(lines) + "\n"
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text)
        print(f"wrote ledger to {out_path}: measured={measured_h:.1f}h estimated={estimated_h:.1f}h",
              file=sys.stderr)
    else:
        sys.stdout.write(text)


def _write_csv(path, fields, rows):
    if path:
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    else:
        w = csv.DictWriter(sys.stdout, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runbooks")
    ap.add_argument("--pages")
    ap.add_argument("--toil-ledger", dest="toil_ledger")
    ap.add_argument("--automated")
    ap.add_argument("--out")
    args = ap.parse_args()
    try:
        if args.runbooks:
            rank(args.runbooks, args.pages, args.out)
            return 0
        if args.toil_ledger and args.automated:
            ledger(args.toil_ledger, args.automated, args.out)
            return 0
    except (OSError, csv.Error, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    ap.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
