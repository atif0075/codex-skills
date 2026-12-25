#!/usr/bin/env python3
"""Fuse retrieval runs with Reciprocal Rank Fusion and score them against qrels.

Inputs use the TREC formats every IR toolkit can emit:
  qrels:  <query_id> <ignored> <doc_id> <relevance>      (relevance > 0 = relevant)
  run:    <query_id> Q0 <doc_id> <rank> <score> <tag>

Usage:
  python3 rrf_eval.py --qrels qrels.txt bm25.run dense.run
  python3 rrf_eval.py --qrels qrels.txt bm25.run dense.run --fuse --k 60 --depth 100 \
      --write-fused fused.run --cutoff 10

Prints Recall@k, MRR@k and nDCG@k per run (and for the fused run with --fuse).
Exits 1 on malformed input or when no query in the runs has judgments.
"""
from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict


def read_qrels(path: str) -> dict[str, dict[str, int]]:
    qrels: dict[str, dict[str, int]] = defaultdict(dict)
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            parts = line.split()
            if not parts:
                continue
            if len(parts) != 4:
                sys.exit(f"error: {path}:{n}: expected 4 columns, got {len(parts)}")
            qid, _, doc, rel = parts
            qrels[qid][doc] = int(rel)
    return qrels


def read_run(path: str) -> dict[str, list[str]]:
    scored: dict[str, list[tuple[float, str]]] = defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            parts = line.split()
            if not parts:
                continue
            if len(parts) < 5:
                sys.exit(f"error: {path}:{n}: expected TREC run line (qid Q0 doc rank score tag)")
            qid, _, doc, _rank, score = parts[:5]
            scored[qid].append((float(score), doc))
    # Rank by score descending; ties broken by doc id for determinism.
    return {q: [d for _, d in sorted(v, key=lambda t: (-t[0], t[1]))] for q, v in scored.items()}


def rrf(runs: list[dict[str, list[str]]], k: int, depth: int) -> dict[str, list[tuple[str, float]]]:
    fused: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for run in runs:
        for qid, docs in run.items():
            for rank, doc in enumerate(docs[:depth], 1):
                fused[qid][doc] += 1.0 / (k + rank)
    return {q: sorted(d.items(), key=lambda t: (-t[1], t[0])) for q, d in fused.items()}


def metrics(ranked: list[str], judged: dict[str, int], cutoff: int) -> tuple[float, float, float]:
    relevant = {d for d, r in judged.items() if r > 0}
    top = ranked[:cutoff]
    recall = len(relevant.intersection(top)) / len(relevant) if relevant else 0.0
    mrr = next((1.0 / i for i, d in enumerate(top, 1) if d in relevant), 0.0)
    dcg = sum((2 ** judged.get(d, 0) - 1) / math.log2(i + 1) for i, d in enumerate(top, 1))
    ideal = sorted((r for r in judged.values() if r > 0), reverse=True)[:cutoff]
    idcg = sum((2 ** r - 1) / math.log2(i + 1) for i, r in enumerate(ideal, 1))
    return recall, mrr, (dcg / idcg if idcg else 0.0)


def evaluate(name: str, run: dict[str, list[str]], qrels: dict[str, dict[str, int]], cutoff: int) -> int:
    qids = [q for q in qrels if any(r > 0 for r in qrels[q].values())]
    if not qids:
        sys.exit("error: qrels contain no relevant judgments")
    totals = [0.0, 0.0, 0.0]
    for q in qids:  # queries missing from the run score 0, as they should
        for i, v in enumerate(metrics(run.get(q, []), qrels[q], cutoff)):
            totals[i] += v
    n = len(qids)
    covered = sum(1 for q in qids if q in run)
    print(f"{name:<28} {totals[0]/n:>10.4f} {totals[1]/n:>8.4f} {totals[2]/n:>8.4f} {covered:>5}/{n}")
    return covered


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", help="TREC run files")
    ap.add_argument("--qrels", required=True)
    ap.add_argument("--cutoff", type=int, default=10)
    ap.add_argument("--fuse", action="store_true", help="also evaluate an RRF fusion of all runs")
    ap.add_argument("--k", type=int, default=60, help="RRF constant (default 60)")
    ap.add_argument("--depth", type=int, default=100, help="ranks per run fed into fusion")
    ap.add_argument("--write-fused", help="write the fused run in TREC format")
    a = ap.parse_args()

    qrels = read_qrels(a.qrels)
    runs = [read_run(p) for p in a.runs]
    c = a.cutoff
    print(f"{'run':<28} {'Recall@'+str(c):>10} {'MRR@'+str(c):>8} {'nDCG@'+str(c):>8} {'q':>11}")
    covered = [evaluate(p, r, qrels, c) for p, r in zip(a.runs, runs)]
    if a.fuse:
        fused = rrf(runs, a.k, a.depth)
        evaluate(f"rrf(k={a.k},depth={a.depth})", {q: [d for d, _ in v] for q, v in fused.items()}, qrels, c)
        if a.write_fused:
            with open(a.write_fused, "w", encoding="utf-8") as f:
                for q, docs in fused.items():
                    for rank, (d, s) in enumerate(docs, 1):
                        f.write(f"{q} Q0 {d} {rank} {s:.6f} rrf\n")
            print(f"wrote {a.write_fused}")
    if max(covered) == 0:
        print("error: no judged query appears in any run; check query ids", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
