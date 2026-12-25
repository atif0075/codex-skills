#!/usr/bin/env python3
"""Retrieval metrics from a JSONL run file (standard library only).

Each line is one query:
  {"id": "q17", "retrieved": ["doc3#2", "doc9#1", ...],      # ranked, best first
   "relevant": ["doc3#2", "doc4#0"],                           # or {"doc3#2": 2, "doc4#0": 1}
   "tags": ["billing"]}                                        # optional

Usage:
  python3 retrieval_metrics.py RUN.jsonl [--k 1,5,10,20] [--by-tag]
                               [--gate-recall 10:0.80] [--doc-level]

Prints hit rate, recall, precision and nDCG at each k, plus MRR. --doc-level
compares document ids only (the part before '#'), useful when chunk ids changed
between index versions. --gate-recall K:MIN exits 1 if recall@K is below MIN.
Queries with no relevant ids are reported and excluded from averages.
"""
import argparse
import json
import math
import sys
from collections import defaultdict


def norm(i, doc_level):
    return i.split("#", 1)[0] if doc_level else i


def load(path, doc_level):
    rows, empty = [], []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                sys.exit(f"{path}:{n}: invalid JSON ({e.msg})")
            rel = obj.get("relevant") or {}
            if isinstance(rel, list):
                rel = {r: 1 for r in rel}
            grades = {}
            for k, g in rel.items():
                key = norm(k, doc_level)
                grades[key] = max(grades.get(key, 0), g)
            seen, ranked = set(), []
            for r in obj.get("retrieved", []):
                key = norm(r, doc_level)
                if key not in seen:          # dedupe after doc-level collapse
                    seen.add(key)
                    ranked.append(key)
            row = {"id": obj.get("id", f"line{n}"), "ranked": ranked, "grades": grades,
                   "tags": obj.get("tags") or []}
            (rows if grades else empty).append(row)
    return rows, empty


def metrics(row, ks):
    ranked, grades = row["ranked"], row["grades"]
    rel = {k for k, g in grades.items() if g > 0}
    out = {}
    rr = 0.0
    for i, d in enumerate(ranked, 1):
        if d in rel:
            rr = 1.0 / i
            break
    out["mrr"] = rr
    ideal = sorted(grades.values(), reverse=True)
    for k in ks:
        top = ranked[:k]
        hits = sum(1 for d in top if d in rel)
        out[f"hit@{k}"] = 1.0 if hits else 0.0
        out[f"recall@{k}"] = hits / len(rel)
        out[f"precision@{k}"] = hits / k
        dcg = sum((2 ** grades.get(d, 0) - 1) / math.log2(i + 1) for i, d in enumerate(top, 1))
        idcg = sum((2 ** g - 1) / math.log2(i + 1) for i, g in enumerate(ideal[:k], 1))
        out[f"ndcg@{k}"] = dcg / idcg if idcg else 0.0
    return out


def average(rows, ks):
    acc = defaultdict(float)
    for r in rows:
        for m, v in metrics(r, ks).items():
            acc[m] += v
    return {m: v / len(rows) for m, v in acc.items()} if rows else {}


def table(title, avg, ks, n):
    print(f"\n{title} (n={n})")
    print(f"  {'k':>4} {'hit':>7} {'recall':>7} {'prec':>7} {'ndcg':>7}")
    for k in ks:
        print(f"  {k:>4} {avg[f'hit@{k}']:7.3f} {avg[f'recall@{k}']:7.3f} "
              f"{avg[f'precision@{k}']:7.3f} {avg[f'ndcg@{k}']:7.3f}")
    print(f"  MRR {avg['mrr']:.3f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--k", default="1,5,10,20")
    ap.add_argument("--by-tag", action="store_true")
    ap.add_argument("--doc-level", action="store_true")
    ap.add_argument("--gate-recall", help="K:MIN, e.g. 10:0.8")
    a = ap.parse_args()
    ks = sorted({int(x) for x in a.k.split(",") if x.strip()})
    if a.gate_recall:
        gk = int(a.gate_recall.split(":")[0])
        if gk not in ks:
            ks.append(gk)
            ks.sort()

    rows, empty = load(a.run, a.doc_level)
    if not rows:
        sys.exit("no queries with relevant ids")
    avg = average(rows, ks)
    table("all queries", avg, ks, len(rows))
    if empty:
        print(f"\n  note: {len(empty)} query(ies) without relevant ids excluded, e.g. "
              f"{[r['id'] for r in empty[:5]]}")
    if a.by_tag:
        groups = defaultdict(list)
        for r in rows:
            for t in r["tags"] or ["(untagged)"]:
                groups[t].append(r)
        for t in sorted(groups):
            table(f"tag {t}", average(groups[t], ks), ks, len(groups[t]))
    worst = sorted(rows, key=lambda r: metrics(r, ks)["mrr"])[:10]
    misses = [r["id"] for r in worst if metrics(r, ks)["mrr"] == 0]
    if misses:
        print(f"\nqueries with no relevant result retrieved: {misses}")

    if a.gate_recall:
        k, minimum = a.gate_recall.split(":")
        val = avg[f"recall@{int(k)}"]
        ok = val >= float(minimum)
        print(f"\nGATE recall@{k} = {val:.3f} (min {float(minimum):.3f}): {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
