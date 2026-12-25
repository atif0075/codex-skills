#!/usr/bin/env python3
"""Regression gate for LLM eval results (standard library only).

Each results file is JSONL, one line per case:
  {"id": "case-017", "pass": true, "score": 0.9, "tags": ["refund", "critical"]}
"score" and "tags" are optional. Cases are paired by "id".

Usage:
  python3 eval_gate.py CANDIDATE.jsonl [--baseline BASELINE.jsonl]
                       [--min-pass 0.85] [--max-drop 0.02] [--critical-tag critical]

Fails (exit 1) when:
  - candidate pass rate < --min-pass
  - candidate pass rate dropped more than --max-drop versus baseline
  - any baseline-passing case carrying --critical-tag now fails
  - ids are duplicated, or baseline cases are missing from the candidate run
Prints per-tag pass rates, flipped cases, and an exact two-sided sign test on the
flips so a 1-2 case wobble is not mistaken for a real change.
"""
import argparse
import json
import math
import sys
from collections import defaultdict


def load(path):
    rows, errors = {}, []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"{path}:{n}: invalid JSON ({e.msg})")
                continue
            cid = obj.get("id")
            if cid is None or not isinstance(obj.get("pass"), bool):
                errors.append(f"{path}:{n}: needs string 'id' and boolean 'pass'")
                continue
            if cid in rows:
                errors.append(f"{path}:{n}: duplicate id {cid!r}")
            rows[cid] = obj
    return rows, errors


def rate(rows):
    return sum(r["pass"] for r in rows.values()) / len(rows) if rows else 0.0


def sign_test(a, b):
    """Two-sided exact binomial test on a improvements vs b regressions."""
    n = a + b
    if n == 0:
        return 1.0
    k = min(a, b)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def by_tag(rows):
    acc = defaultdict(lambda: [0, 0])
    for r in rows.values():
        for t in r.get("tags", []) or ["(untagged)"]:
            acc[t][0] += r["pass"]
            acc[t][1] += 1
    return acc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidate")
    ap.add_argument("--baseline")
    ap.add_argument("--min-pass", type=float, default=0.0)
    ap.add_argument("--max-drop", type=float, default=0.02)
    ap.add_argument("--critical-tag", default="critical")
    a = ap.parse_args()

    cand, errs = load(a.candidate)
    base, berrs = load(a.baseline) if a.baseline else ({}, [])
    failures = errs + berrs
    if not cand:
        failures.append("candidate has no cases")

    cr = rate(cand)
    print(f"candidate: {sum(r['pass'] for r in cand.values())}/{len(cand)} passed ({cr:.1%})")
    tags_c = by_tag(cand)
    tags_b = by_tag(base)
    print("\nper tag (candidate vs baseline):")
    for t in sorted(tags_c):
        p, n = tags_c[t]
        line = f"  {t:<24} {p:>4}/{n:<4} {p / n:6.1%}"
        if t in tags_b:
            bp, bn = tags_b[t]
            line += f"   was {bp / bn:6.1%}"
        print(line)

    if cr < a.min_pass:
        failures.append(f"pass rate {cr:.1%} below --min-pass {a.min_pass:.1%}")

    if base:
        br = rate(base)
        missing = sorted(set(base) - set(cand))
        if missing:
            failures.append(f"{len(missing)} baseline case(s) missing from candidate, e.g. {missing[:5]}")
        shared = set(base) & set(cand)
        regressed = sorted(i for i in shared if base[i]["pass"] and not cand[i]["pass"])
        improved = sorted(i for i in shared if not base[i]["pass"] and cand[i]["pass"])
        print(f"\nbaseline: {br:.1%}  delta: {cr - br:+.1%}")
        print(f"flips: {len(improved)} improved, {len(regressed)} regressed, "
              f"sign-test p={sign_test(len(improved), len(regressed)):.3f}")
        for i in regressed[:30]:
            print(f"  REGRESSED {i} tags={cand[i].get('tags', [])}")
        for i in improved[:30]:
            print(f"  improved  {i}")
        if br - cr > a.max_drop:
            failures.append(f"pass rate dropped {br - cr:.1%} (> --max-drop {a.max_drop:.1%})")
        crit = [i for i in regressed if a.critical_tag in (cand[i].get("tags") or [])]
        if crit:
            failures.append(f"critical case(s) regressed: {crit}")

    print()
    for f in failures:
        print(f"GATE FAIL: {f}")
    print("GATE PASS" if not failures else f"GATE FAILED ({len(failures)} reason(s))")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
