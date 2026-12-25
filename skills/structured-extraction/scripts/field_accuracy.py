#!/usr/bin/env python3
"""Score LLM extraction output against hand-labelled gold records, field by field.

Both files are JSONL, one object per document, joined on an ID field.
Nested objects are flattened to dotted paths (vendor.name). Lists are compared
as unordered multisets of normalised items.

Usage:
  python3 field_accuracy.py --gold gold.jsonl --pred pred.jsonl [--id doc_id]
                            [--num-tol 0.01] [--min 0.95] [--show-errors 5]

Per field it reports:
  acc         share of documents where pred == gold after normalisation
  invented    gold is null/missing but pred has a value (hallucination)
  missed      gold has a value but pred is null/missing
  wrong       both present but different
Exit status 1 if any field's accuracy is below --min, or on malformed input.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter, defaultdict


def load(path: str, id_field: str) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                sys.exit(f"error: {path}:{n}: invalid JSON ({e.msg})")
            if id_field not in obj:
                sys.exit(f"error: {path}:{n}: missing id field '{id_field}'")
            rows[str(obj[id_field])] = obj
    return rows


def flatten(obj: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


def norm(v, tol: float):
    if v is None or v == "" or v == []:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v) / tol) * tol if tol else float(v)
    if isinstance(v, str):
        s = " ".join(unicodedata.normalize("NFKC", v).casefold().split())
        try:  # "1,234.50" and "1234.5" compare equal
            return norm(float(s.replace(",", "")), tol)
        except ValueError:
            return s
    if isinstance(v, list):
        items = [json.dumps(norm(i, tol), sort_keys=True) if isinstance(i, (dict, list)) else norm(i, tol) for i in v]
        return tuple(sorted(Counter(map(str, items)).items()))
    if isinstance(v, dict):
        return json.dumps({k: norm(x, tol) for k, x in v.items()}, sort_keys=True, default=str)
    return v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gold", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--id", default="doc_id")
    ap.add_argument("--num-tol", type=float, default=0.01, help="numeric rounding step (0 = exact)")
    ap.add_argument("--min", type=float, default=0.0, help="fail if any field accuracy is below this")
    ap.add_argument("--show-errors", type=int, default=3, help="example mismatches per field")
    a = ap.parse_args()

    gold, pred = load(a.gold, a.id), load(a.pred, a.id)
    if not gold:
        sys.exit("error: gold file is empty")
    missing_docs = sorted(set(gold) - set(pred))

    stats = defaultdict(Counter)
    examples = defaultdict(list)
    for doc_id, g in gold.items():
        gf = flatten({k: v for k, v in g.items() if k != a.id})
        pf = flatten({k: v for k, v in pred.get(doc_id, {}).items() if k != a.id})
        for field in sorted(set(gf) | set(pf)):
            gv, pv = norm(gf.get(field), a.num_tol), norm(pf.get(field), a.num_tol)
            if field not in gf:
                stats[field]["extra_field"] += 1
                continue
            s = stats[field]
            s["n"] += 1
            if gv == pv:
                s["ok"] += 1
                continue
            kind = "invented" if gv is None else "missed" if pv is None else "wrong"
            s[kind] += 1
            if len(examples[field]) < a.show_errors:
                examples[field].append((doc_id, kind, gf.get(field), pf.get(field)))

    print(f"documents: gold={len(gold)} pred={len(pred)} missing_in_pred={len(missing_docs)}")
    print(f"{'field':<32} {'acc':>6} {'invented':>9} {'missed':>7} {'wrong':>6} {'n':>5}")
    failing = []
    for field, s in sorted(stats.items()):
        if not s["n"]:
            print(f"{field:<32} {'-':>6}  (not in gold schema; appeared {s['extra_field']}x in pred)")
            continue
        acc = s["ok"] / s["n"]
        flag = "  <-- below min" if acc < a.min else ""
        print(f"{field:<32} {acc:>6.3f} {s['invented']:>9} {s['missed']:>7} {s['wrong']:>6} {s['n']:>5}{flag}")
        if acc < a.min:
            failing.append(field)
    for field, ex in examples.items():
        for doc_id, kind, gv, pv in ex:
            print(f"  [{field}] {doc_id} {kind}: gold={gv!r} pred={pv!r}")
    if missing_docs:
        print(f"missing documents (scored as null predictions): {', '.join(missing_docs[:10])}")
    if failing:
        print(f"FAIL: {len(failing)} field(s) below {a.min}: {', '.join(failing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
