#!/usr/bin/env python3
"""Three-point estimate roll-up with PERT and Monte Carlo simulation.

Input: a work breakdown CSV with columns
  id, task, phase, optimistic, likely, pessimistic[, risk_ids][, notes]
Units are whatever you use consistently (ideal person-days is the usual choice).
Optional risk register CSV (--risks) with columns
  id, risk, probability, impact_low, impact_high
where probability is 0-1 and impacts are in the same unit, added when the risk fires.

Output (stdout, markdown): per-phase and total PERT mean and standard deviation, Monte Carlo
P50/P80/P90 for the total with and without risks, sensitivity (which tasks drive variance),
and data-quality warnings (single-point estimates, very wide ranges, tasks too large to estimate).

Monte Carlo samples each task from a beta-PERT distribution. Tasks are independent by default,
which understates real spread; --correlation adds a shared factor (0-1) so overruns move together.

Usage
  estimate.py wbs.csv [--risks risks.csv] [--runs 20000] [--seed 7] [--correlation 0.3]
              [--rate 1200 --currency USD] [--contingency-percentile 80] [--json out.json]
Exit codes: 0 ok, 1 data-quality warnings found (still prints results), 2 input error.
Standard library only.
"""
import argparse
import csv
import json
import math
import random
import statistics
import sys


def fnum(row, key, lineno):
    try:
        return float(str(row[key]).strip())
    except (KeyError, ValueError):
        raise SystemExit(f"error: line {lineno}: column {key!r} must be a number, got {row.get(key)!r}")


def load_wbs(path):
    tasks = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for lineno, row in enumerate(csv.DictReader(fh), start=2):
            if not (row.get("id") or "").strip():
                continue
            o, m, p = fnum(row, "optimistic", lineno), fnum(row, "likely", lineno), fnum(row, "pessimistic", lineno)
            if not (o <= m <= p):
                raise SystemExit(f"error: line {lineno} ({row['id']}): need optimistic <= likely <= pessimistic")
            tasks.append({"id": row["id"].strip(), "task": (row.get("task") or "").strip(),
                          "phase": (row.get("phase") or "Unphased").strip() or "Unphased",
                          "o": o, "m": m, "p": p})
    if not tasks:
        raise SystemExit("error: no tasks in WBS")
    return tasks


def load_risks(path):
    risks = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for lineno, row in enumerate(csv.DictReader(fh), start=2):
            if not (row.get("id") or "").strip():
                continue
            prob = fnum(row, "probability", lineno)
            lo, hi = fnum(row, "impact_low", lineno), fnum(row, "impact_high", lineno)
            if not 0 <= prob <= 1 or lo > hi:
                raise SystemExit(f"error: risks line {lineno}: probability 0-1 and impact_low <= impact_high")
            risks.append({"id": row["id"].strip(), "risk": (row.get("risk") or "").strip(),
                          "prob": prob, "lo": lo, "hi": hi})
    return risks


def pert(t):
    mean = (t["o"] + 4 * t["m"] + t["p"]) / 6
    sd = (t["p"] - t["o"]) / 6
    return mean, sd


def sample_pert(t):
    """Draw one sample from the beta-PERT distribution defined by O, M, P."""
    o, m, p = t["o"], t["m"], t["p"]
    if p == o:
        return o
    a = 1 + 4 * (m - o) / (p - o)
    b = 1 + 4 * (p - m) / (p - o)
    return o + random.betavariate(a, b) * (p - o)


def percentile(sorted_vals, pct):
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * pct / 100
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def simulate(tasks, risks, runs, correlation):
    totals_no_risk, totals_risk = [], []
    for _ in range(runs):
        shared = random.gauss(0, 1)
        total = 0.0
        for t in tasks:
            x = sample_pert(t)
            if correlation > 0 and t["p"] > t["o"]:
                # push the sample toward the optimistic or pessimistic end together with other tasks
                shift = correlation * shared * (t["p"] - t["o"]) / 6
                x = min(max(x + shift, t["o"]), t["p"])
            total += x
        totals_no_risk.append(total)
        extra = 0.0
        for r in risks:
            if random.random() < r["prob"]:
                extra += random.uniform(r["lo"], r["hi"])
        totals_risk.append(total + extra)
    totals_no_risk.sort()
    totals_risk.sort()
    return totals_no_risk, totals_risk


def fmt(x):
    return f"{x:,.1f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wbs")
    ap.add_argument("--risks")
    ap.add_argument("--runs", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--correlation", type=float, default=0.0, help="0-1 shared overrun factor (default 0)")
    ap.add_argument("--rate", type=float, help="cost per unit (e.g. per person-day)")
    ap.add_argument("--currency", default="USD")
    ap.add_argument("--contingency-percentile", type=int, default=80)
    ap.add_argument("--max-task", type=float, default=10.0, help="warn when likely exceeds this many units")
    ap.add_argument("--json", metavar="OUT")
    args = ap.parse_args()

    if not 0 <= args.correlation <= 1:
        print("error: --correlation must be between 0 and 1", file=sys.stderr)
        return 2
    random.seed(args.seed)
    tasks = load_wbs(args.wbs)
    risks = load_risks(args.risks) if args.risks else []

    warnings = []
    for t in tasks:
        if t["o"] == t["m"] == t["p"]:
            warnings.append(f"{t['id']}: single-point estimate (O=M=P); ask why there is no uncertainty")
        if t["o"] > 0 and t["p"] / t["o"] > 4:
            warnings.append(f"{t['id']}: pessimistic is {t['p'] / t['o']:.1f}x optimistic; split the task or run a spike")
        if t["m"] > args.max_task:
            warnings.append(f"{t['id']}: likely {t['m']:g} > {args.max_task:g}; decompose further")

    phases = {}
    for t in tasks:
        mean, sd = pert(t)
        ph = phases.setdefault(t["phase"], {"o": 0, "m": 0, "p": 0, "mean": 0, "var": 0, "n": 0})
        ph["o"] += t["o"]; ph["m"] += t["m"]; ph["p"] += t["p"]
        ph["mean"] += mean; ph["var"] += sd * sd; ph["n"] += 1

    total_mean = sum(p["mean"] for p in phases.values())
    total_sd = math.sqrt(sum(p["var"] for p in phases.values()))
    sum_likely = sum(t["m"] for t in tasks)

    nr, wr = simulate(tasks, risks, args.runs, args.correlation)
    pcts = [50, 80, 90]
    res_nr = {p: percentile(nr, p) for p in pcts}
    res_wr = {p: percentile(wr, p) for p in pcts}
    cp = args.contingency_percentile
    contingency = percentile(wr, cp) - total_mean

    print("## Estimate roll-up\n")
    print(f"Tasks: {len(tasks)}  Risks: {len(risks)}  Simulation runs: {args.runs}  Seed: {args.seed}  "
          f"Correlation: {args.correlation}\n")
    print("| Phase | Tasks | Sum O | Sum M | Sum P | PERT mean | PERT sd |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name, p in phases.items():
        print(f"| {name} | {p['n']} | {fmt(p['o'])} | {fmt(p['m'])} | {fmt(p['p'])} | {fmt(p['mean'])} | {fmt(math.sqrt(p['var']))} |")
    print(f"| **Total** | {len(tasks)} | {fmt(sum(t['o'] for t in tasks))} | {fmt(sum_likely)} | "
          f"{fmt(sum(t['p'] for t in tasks))} | {fmt(total_mean)} | {fmt(total_sd)} |\n")

    print("| Total effort | P50 | P80 | P90 |")
    print("|---|---:|---:|---:|")
    print(f"| Tasks only | {fmt(res_nr[50])} | {fmt(res_nr[80])} | {fmt(res_nr[90])} |")
    if risks:
        print(f"| Tasks + risk register | {fmt(res_wr[50])} | {fmt(res_wr[80])} | {fmt(res_wr[90])} |")
    print()
    print(f"Sum of 'likely' values: {fmt(sum_likely)}. Probability the total finishes at or under that: "
          f"{sum(1 for x in wr if x <= sum_likely) / len(wr) * 100:.0f}%")
    print(f"Contingency to reach P{cp} over the PERT mean: {fmt(contingency)} "
          f"({contingency / total_mean * 100:.0f}% of mean)\n")

    if args.rate:
        print(f"| Cost ({args.currency}, at {args.rate:,.0f}/unit) | P50 | P80 | P90 |")
        print("|---|---:|---:|---:|")
        print(f"| Tasks + risks | {res_wr[50] * args.rate:,.0f} | {res_wr[80] * args.rate:,.0f} | {res_wr[90] * args.rate:,.0f} |\n")

    print("### Variance drivers (top 5 tasks by PERT variance)\n")
    ranked = sorted(tasks, key=lambda t: -pert(t)[1])[:5]
    total_var = total_sd ** 2 or 1
    print("| Task | O / M / P | Share of total variance |")
    print("|---|---|---:|")
    for t in ranked:
        sd = pert(t)[1]
        print(f"| {t['id']} {t['task']} | {t['o']:g} / {t['m']:g} / {t['p']:g} | {sd * sd / total_var * 100:.0f}% |")
    print()
    if risks:
        print("### Risk exposure (probability x mean impact)\n")
        print("| Risk | P | Impact range | Expected |")
        print("|---|---:|---|---:|")
        for r in sorted(risks, key=lambda r: -r["prob"] * (r["lo"] + r["hi"]) / 2):
            print(f"| {r['id']} {r['risk']} | {r['prob']:.2f} | {r['lo']:g}-{r['hi']:g} | {r['prob'] * (r['lo'] + r['hi']) / 2:.1f} |")
        print()

    if warnings:
        print("### Data-quality warnings\n")
        for w in warnings:
            print(f"- {w}")
        print()

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"tasks": len(tasks), "pert_mean": total_mean, "pert_sd": total_sd, "sum_likely": sum_likely,
                       "tasks_only": res_nr, "with_risks": res_wr, "contingency_to_p": {str(cp): contingency},
                       "phases": {k: {"mean": v["mean"], "sd": math.sqrt(v["var"])} for k, v in phases.items()},
                       "warnings": warnings, "runs": args.runs, "seed": args.seed,
                       "correlation": args.correlation}, fh, indent=2)
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
