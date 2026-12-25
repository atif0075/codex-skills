#!/usr/bin/env python3
"""Inventory metric definitions across SQL / LookML / Tableau files, and reconcile metric outputs.

Subcommands
  scan DIR [--out inventory.csv]
      Walk DIR for .sql, .lkml, .lookml, .twb, .yml/.yaml and .json files. Extract:
        - SQL:     AGG(expr) [FILTER (...)] AS name      (sum, count, avg, min, max, count distinct)
        - LookML:  measure: name { type: sum  sql: ... ;; }
        - Tableau: <column caption="Name" ...><calculation formula="SUM([x])" .../>
        - dbt/MetricFlow YAML measures (name + agg + expr)
      Writes one CSV row per definition and prints a Markdown conflict report: names that
      normalize to the same metric but have different expressions.

  reconcile LEGACY.csv NEW.csv --keys k1,k2 --legacy-col c --new-col c [--tolerance-pct 0.1]
      Join two metric exports on key columns and report rows whose values differ by more
      than the tolerance, rows missing on either side, and totals. Exit 1 if any.

Read-only (scan writes only the --out CSV you name). Python 3.8+ stdlib only. The
extractor is heuristic: review its output. Exit codes: 0 ok, 1 reconcile mismatches, 2 bad input.
"""
import argparse
import csv
import html
import os
import re
import sys
from collections import defaultdict

AGG = r"(sum|count|avg|average|min|max|median|approx_count_distinct|count_distinct)"
SQL_METRIC = re.compile(
    AGG + r"\s*\(\s*(distinct\s+)?(?P<expr>(?:[^()]|\((?:[^()]|\([^()]*\))*\))*?)\)"
    r"(?P<filter>\s*filter\s*\(\s*where\s+(?:[^()]|\([^()]*\))*\))?"
    r"\s+as\s+(?P<name>\"[^\"]+\"|`[^`]+`|\[[^\]]+\]|[A-Za-z_][\w]*)",
    re.I | re.S,
)
LOOKML_MEASURE = re.compile(r"measure:\s*(?P<name>\w+)\s*\{(?P<body>.*?)\n\s*\}", re.S)
LOOKML_TYPE = re.compile(r"\btype:\s*(\w+)")
LOOKML_SQL = re.compile(r"\bsql:\s*(.*?);;", re.S)
LOOKML_FILTER = re.compile(r"\bfilters:\s*\[(.*?)\]", re.S)
TABLEAU_CALC = re.compile(
    r"<column\b(?P<attrs>[^>]*)>\s*<calculation\b[^>]*formula=(?P<q>[\"'])(?P<formula>.*?)(?P=q)", re.S
)
ATTR = re.compile(r"(\w+)=([\"'])(.*?)\2", re.S)
YAML_MEASURE = re.compile(
    r"-\s*name:\s*(?P<name>[\w]+)\s*\n(?P<body>(?:\s+(?!-\s*name:).*\n?){0,8})", re.M
)
WS = re.compile(r"\s+")
STOP = {"total", "sum", "count", "num", "number", "of", "the", "metric", "kpi", "value", "amt", "all"}
SYN = {"rev": "revenue", "revenues": "revenue", "users": "user", "customers": "customer",
       "orders": "order", "amount": "revenue", "sales": "revenue", "mau": "monthly_active_user",
       "dau": "daily_active_user", "active": "active"}


def norm_name(name):
    n = name.strip("\"`[]").lower()
    n = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
    toks = [SYN.get(t, t) for t in n.split("_") if t and t not in STOP]
    return "_".join(sorted(toks)) or n


def norm_expr(expr):
    e = WS.sub(" ", expr or "").strip().lower()
    e = re.sub(r"\$\{table\}\.|\b\w+\.(?=\w)", "", e)  # drop table qualifiers
    e = re.sub(r"\s*([(),*/+<>=-])\s*", r"\1", e)  # spacing around operators is not meaningful
    return e


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def scan_file(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return []
    out = []
    low = path.lower()
    if low.endswith((".sql", ".json", ".twb", ".lkml", ".lookml")):
        body = html.unescape(text) if low.endswith(".twb") else text
        if low.endswith(".json"):
            body = body.replace("\\n", "\n").replace('\\"', '"')
        for m in SQL_METRIC.finditer(body):
            agg = m.group(1).lower() + (" distinct" if m.group(2) else "")
            flt = (m.group("filter") or "").strip()
            out.append(dict(name=m.group("name").strip("\"`[]"), aggregation=agg,
                            expression=WS.sub(" ", m.group("expr")).strip(), filter=WS.sub(" ", flt),
                            kind="sql", file=path, line=line_of(body, m.start())))
    if low.endswith((".lkml", ".lookml")):
        for m in LOOKML_MEASURE.finditer(text):
            b = m.group("body")
            t = LOOKML_TYPE.search(b)
            s = LOOKML_SQL.search(b)
            fl = LOOKML_FILTER.search(b)
            out.append(dict(name=m.group("name"), aggregation=(t.group(1) if t else "?"),
                            expression=WS.sub(" ", s.group(1)).strip() if s else "",
                            filter=WS.sub(" ", fl.group(1)).strip() if fl else "",
                            kind="lookml", file=path, line=line_of(text, m.start())))
    if low.endswith(".twb"):
        for m in TABLEAU_CALC.finditer(text):
            attrs = {k: v for k, _, v in ATTR.findall(m.group("attrs"))}
            name = attrs.get("caption") or attrs.get("name", "").strip("[]")
            formula = html.unescape(m.group("formula"))
            agg = re.match(r"\s*(SUM|COUNTD|COUNT|AVG|MIN|MAX|MEDIAN)\s*\(", formula, re.I)
            out.append(dict(name=name, aggregation=(agg.group(1).lower() if agg else "calc"),
                            expression=WS.sub(" ", formula).strip(), filter="",
                            kind="tableau", file=path, line=line_of(text, m.start())))
    if low.endswith((".yml", ".yaml")) and "measures:" in text:
        seg = text[text.index("measures:"):]
        for m in YAML_MEASURE.finditer(seg):
            b = m.group("body")
            agg = re.search(r"\bagg:\s*(\w+)", b)
            if not agg:
                continue
            ex = re.search(r"\bexpr:\s*(.+)", b)
            out.append(dict(name=m.group("name"), aggregation=agg.group(1),
                            expression=(ex.group(1).strip().strip("\"'") if ex else m.group("name")),
                            filter="", kind="metricflow", file=path,
                            line=line_of(text, text.index("measures:") + m.start())))
    return out


def cmd_scan(a):
    if not os.path.isdir(a.dir):
        print(f"error: not a directory: {a.dir}", file=sys.stderr)
        return 2
    rows = []
    exts = (".sql", ".lkml", ".lookml", ".twb", ".yml", ".yaml", ".json")
    for root, dirs, files in os.walk(a.dir):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "target", "dbt_packages")]
        for fn in sorted(files):
            if fn.lower().endswith(exts):
                rows.extend(scan_file(os.path.join(root, fn)))
    for r in rows:
        r["metric_key"] = norm_name(r["name"])
        r["definition_key"] = f"{r['aggregation'].lower()}|{norm_expr(r['expression'])}|{norm_expr(r['filter'])}"
        r["used_in"] = ""
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["metric_key", "name", "aggregation", "expression", "filter",
                                              "kind", "file", "line", "definition_key", "used_in"])
            w.writeheader()
            w.writerows(sorted(rows, key=lambda r: (r["metric_key"], r["file"], r["line"])))
    by_key = defaultdict(list)
    for r in rows:
        by_key[r["metric_key"]].append(r)
    conflicts = {k: v for k, v in by_key.items() if len({r["definition_key"] for r in v}) > 1}
    print("# Metric inventory")
    print()
    print(f"Definitions found: {len(rows)}  Distinct metric names (normalized): {len(by_key)}  "
          f"Names with conflicting definitions: {len(conflicts)}")
    if a.out:
        print(f"Inventory CSV: {a.out}")
    print()
    print("Heuristic extraction: review the CSV, remove non-metrics, add what was missed.")
    for k in sorted(conflicts, key=lambda k: -len(conflicts[k])):
        variants = defaultdict(list)
        for r in conflicts[k]:
            variants[r["definition_key"]].append(r)
        print()
        print(f"## {k} ({len(variants)} variants)")
        print()
        print("| Variant | Name as written | Aggregation | Expression | Filter | Found at |")
        print("|---|---|---|---|---|---|")
        for i, (dk, rs) in enumerate(sorted(variants.items(), key=lambda kv: -len(kv[1])), 1):
            r0 = rs[0]
            locs = "; ".join(f"{os.path.relpath(r['file'], a.dir)}:{r['line']}" for r in rs[:4])
            if len(rs) > 4:
                locs += f"; +{len(rs) - 4} more"
            cell = lambda s: (s or "").replace("|", "\\|")[:120]
            print(f"| {chr(64 + i) if i < 27 else i} | {cell(r0['name'])} | {r0['aggregation']} | "
                  f"`{cell(r0['expression'])}` | {cell(r0['filter'])} | {locs} |")
    return 0


def read_metric_csv(path, keys, col):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            r = csv.DictReader(f)
            missing = [k for k in keys + [col] if k not in (r.fieldnames or [])]
            if missing:
                print(f"error: {path} lacks columns {missing}; has {r.fieldnames}", file=sys.stderr)
                sys.exit(2)
            out = {}
            for row in r:
                key = tuple(row[k].strip() for k in keys)
                v = row[col].strip().replace(",", "")
                out[key] = out.get(key, 0.0) + (float(v) if v not in ("", "null", "None") else 0.0)
            return out
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)


def cmd_reconcile(a):
    keys = [k.strip() for k in a.keys.split(",") if k.strip()]
    legacy = read_metric_csv(a.legacy, keys, a.legacy_col)
    new = read_metric_csv(a.new, keys, a.new_col)
    bad = []
    only_l = sorted(set(legacy) - set(new))
    only_n = sorted(set(new) - set(legacy))
    for k in sorted(set(legacy) & set(new)):
        l, n = legacy[k], new[k]
        base = max(abs(l), abs(n))
        pct = 0.0 if base == 0 else 100.0 * abs(l - n) / base
        if pct > a.tolerance_pct and abs(l - n) > a.abs_tolerance:
            bad.append((k, l, n, pct))
    tl, tn = sum(legacy.values()), sum(new.values())
    print(f"# Reconciliation: {a.legacy_col} (legacy) vs {a.new_col} (new)")
    print()
    print(f"Keys: {', '.join(keys)}  Rows legacy: {len(legacy)}  new: {len(new)}  "
          f"tolerance: {a.tolerance_pct}% (and > {a.abs_tolerance} absolute)")
    tp = 0.0 if max(abs(tl), abs(tn)) == 0 else 100 * abs(tl - tn) / max(abs(tl), abs(tn))
    print(f"Totals: legacy {tl:,.4f}  new {tn:,.4f}  diff {tn - tl:+,.4f} ({tp:.4f}%)")
    print()
    print(f"Rows outside tolerance: {len(bad)}  Only in legacy: {len(only_l)}  Only in new: {len(only_n)}")
    if bad:
        print()
        print("| " + " | ".join(keys) + " | legacy | new | diff % |")
        print("|" + "---|" * (len(keys) + 3))
        for k, l, n, pct in sorted(bad, key=lambda x: -x[3])[: a.max_rows]:
            print("| " + " | ".join(k) + f" | {l:,.4f} | {n:,.4f} | {pct:.3f} |")
    for title, ks, src in (("Only in legacy", only_l, legacy), ("Only in new", only_n, new)):
        if ks:
            print()
            print(f"{title} (first {min(len(ks), a.max_rows)}):")
            for k in ks[: a.max_rows]:
                print(f"  {', '.join(k)}: {src[k]:,.4f}")
    ok = not bad and not only_l and not only_n
    print()
    print("result:", "MATCH" if ok else "MISMATCH")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="extract metric definitions and report conflicts")
    s.add_argument("dir")
    s.add_argument("--out", help="write the inventory CSV here")
    r = sub.add_parser("reconcile", help="compare legacy vs new metric output")
    r.add_argument("legacy")
    r.add_argument("new")
    r.add_argument("--keys", required=True, help="comma-separated key columns present in both files")
    r.add_argument("--legacy-col", required=True)
    r.add_argument("--new-col", required=True)
    r.add_argument("--tolerance-pct", type=float, default=0.0)
    r.add_argument("--abs-tolerance", type=float, default=1e-9, help="ignore differences at or below this absolute amount")
    r.add_argument("--max-rows", type=int, default=50)
    a = ap.parse_args()
    return cmd_scan(a) if a.cmd == "scan" else cmd_reconcile(a)


if __name__ == "__main__":
    sys.exit(main())
