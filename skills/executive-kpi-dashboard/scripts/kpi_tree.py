#!/usr/bin/env python3
"""KPI tree tooling for an executive dashboard.

Subcommands
  validate SPEC                      check the KPI spec (owners, definitions, targets, SQL files,
                                     freshness sources, tree integrity)
  tree SPEC                          print the KPI tree by goal
  freshness-sql SPEC --dialect D     print one SQL query reporting freshness of every source table
                                     (dialects: snowflake, bigquery, postgres, databricks)
  review SPEC VALUES.csv             print a pre-filled weekly review (values.csv columns:
                                     kpi_id,period,value[,plan]); off-track KPIs first

SPEC is JSON (stdlib) or YAML (requires PyYAML). Read-only; prints to stdout.
Exit codes: 0 ok, 1 validation failed, 2 bad input.
"""
import argparse
import csv
import json
import os
import re
import sys

UNITS_FIXED = {"count", "percent", "ratio", "days", "hours", "minutes", "months"}
DIRECTIONS = {"up", "down", "range"}
CADENCES = {"daily", "weekly", "monthly", "quarterly"}
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*(\.[A-Za-z_][A-Za-z0-9_$-]*){0,2}$")


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def load_spec(path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        die(str(e))
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml  # type: ignore
        except ImportError:
            die("YAML specs need PyYAML (pip install pyyaml); or use JSON")
        spec = yaml.safe_load(text)
    else:
        try:
            spec = json.loads(text)
        except json.JSONDecodeError as e:
            die(f"spec is not valid JSON: {e}")
    if not isinstance(spec, dict) or not isinstance(spec.get("kpis"), list):
        die("spec must be a mapping with a 'kpis' list")
    return spec


def validate(spec, spec_path):
    errs, warns = [], []
    goals = {g.get("id") for g in spec.get("goals", [])}
    if not goals:
        errs.append("no goals defined")
    kpis = spec["kpis"]
    ids = [k.get("id") for k in kpis]
    by_id = {}
    for k in kpis:
        kid = k.get("id")
        if not kid or not re.fullmatch(r"[a-z][a-z0-9_]*", str(kid)):
            errs.append(f"kpi id {kid!r} must be snake_case")
            continue
        if kid in by_id:
            errs.append(f"duplicate kpi id {kid}")
        by_id[kid] = k
    base = os.path.dirname(os.path.abspath(spec_path))
    for kid, k in by_id.items():
        p = f"kpi '{kid}'"
        for field in ("name", "owner", "definition", "unit", "direction", "cadence", "sql", "goal"):
            if not k.get(field):
                errs.append(f"{p}: missing {field}")
        if k.get("goal") and k["goal"] not in goals:
            errs.append(f"{p}: goal '{k['goal']}' not defined")
        if k.get("direction") and k["direction"] not in DIRECTIONS:
            errs.append(f"{p}: direction must be one of {sorted(DIRECTIONS)}")
        if k.get("cadence") and k["cadence"] not in CADENCES:
            errs.append(f"{p}: cadence must be one of {sorted(CADENCES)}")
        u = k.get("unit")
        if u and u not in UNITS_FIXED and not re.fullmatch(r"[A-Z]{3}", str(u)):
            errs.append(f"{p}: unit '{u}' not a known unit or ISO currency code")
        t = k.get("target") or {}
        if k.get("direction") == "range":
            if "low" not in t or "high" not in t:
                errs.append(f"{p}: range direction needs target.low and target.high")
        elif "value" not in t:
            errs.append(f"{p}: missing target.value")
        if t and not t.get("source"):
            warns.append(f"{p}: target has no source (plan, OKR, board)")
        if k.get("sql") and not os.path.exists(os.path.join(base, k["sql"])):
            errs.append(f"{p}: sql file not found: {k['sql']}")
        srcs = k.get("sources") or []
        if not srcs:
            errs.append(f"{p}: no sources with freshness rules")
        for s in srcs:
            if not s.get("table") or not s.get("ts_col") or s.get("max_delay_hours") is None:
                errs.append(f"{p}: each source needs table, ts_col, max_delay_hours")
            elif not IDENT.match(s["table"]) or not IDENT.match(s["ts_col"]):
                errs.append(f"{p}: source table/ts_col must be plain identifiers")
        par = k.get("parent")
        if par is not None and par not in by_id:
            errs.append(f"{p}: parent '{par}' does not exist")
        if k.get("counter_metric") and k["counter_metric"] not in by_id:
            warns.append(f"{p}: counter_metric '{k['counter_metric']}' is not a KPI in the spec")
        if k.get("tier") not in (1, 2):
            errs.append(f"{p}: tier must be 1 or 2")
    # cycles
    for kid in by_id:
        seen, cur = set(), kid
        while cur is not None and cur in by_id:
            if cur in seen:
                errs.append(f"cycle in parent chain at '{kid}'")
                break
            seen.add(cur)
            cur = by_id[cur].get("parent")
    tier1 = [k for k in by_id.values() if k.get("tier") == 1]
    if len(tier1) > 10:
        warns.append(f"{len(tier1)} tier-1 KPIs; more than ~10 will not fit one screen or one meeting")
    for g in goals:
        if not any(k.get("goal") == g for k in by_id.values()):
            warns.append(f"goal '{g}' has no KPI")
    return errs, warns


def cmd_tree(spec):
    by_parent = {}
    for k in spec["kpis"]:
        by_parent.setdefault(k.get("parent"), []).append(k)

    def walk(k, depth):
        rel = f" [{k['relation']}]" if k.get("relation") else ""
        t = k.get("target") or {}
        tgt = t.get("value", f"{t.get('low')}-{t.get('high')}")
        print(f"{'  ' * depth}- {k['name']} ({k['id']}, tier {k.get('tier')}){rel} owner={k.get('owner')} "
              f"target={tgt} {k.get('unit', '')}")
        for c in by_parent.get(k["id"], []):
            walk(c, depth + 1)

    for g in spec.get("goals", []):
        print(f"Goal {g['id']}: {g.get('statement', '')}")
        for k in by_parent.get(None, []):
            if k.get("goal") == g["id"]:
                walk(k, 1)
    return 0


def freshness_expr(d, ts):
    return {
        "snowflake": f"datediff(minute, max({ts}), current_timestamp()) / 60.0",
        "bigquery": f"timestamp_diff(current_timestamp(), max({ts}), minute) / 60.0",
        "postgres": f"extract(epoch from (now() - max({ts}))) / 3600.0",
        "databricks": f"(unix_timestamp(current_timestamp()) - unix_timestamp(max({ts}))) / 3600.0",
    }[d]


def cmd_freshness(spec, d):
    seen = {}
    for k in spec["kpis"]:
        for s in k.get("sources") or []:
            if not IDENT.match(s.get("table", "")) or not IDENT.match(s.get("ts_col", "")):
                die(f"source {s} is not a plain identifier")
            key = (s["table"], s["ts_col"])
            seen[key] = min(seen.get(key, 1e9), float(s["max_delay_hours"]))
    if not seen:
        die("no sources in spec")
    parts = []
    for (table, ts), maxh in sorted(seen.items()):
        parts.append(f"  select '{table}' as source_table, '{ts}' as ts_col, max({ts}) as last_loaded_at,\n"
                     f"         {freshness_expr(d, ts)} as hours_behind, {maxh:g} as max_delay_hours\n"
                     f"  from {table}")
    print(f"-- generated by kpi_tree.py freshness-sql ({d}); one row per source table")
    print("select source_table, ts_col, last_loaded_at, hours_behind, max_delay_hours,")
    print("       case when last_loaded_at is null or hours_behind > max_delay_hours then 1 else 0 end as stale")
    print("from (")
    print("\n  union all\n".join(parts))
    print(") f\norder by stale desc, hours_behind desc;")
    return 0


def fnum(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def status(k, value, plan):
    r = float((k.get("thresholds") or {}).get("at_risk_pct", 5)) / 100.0
    d = k.get("direction")
    t = k.get("target") or {}
    if d == "range":
        lo, hi = fnum(t.get("low")), fnum(t.get("high"))
        if lo is None or hi is None:
            return "no target"
        if lo <= value <= hi:
            return "on track"
        span = max(abs(lo), abs(hi)) * r
        return "at risk" if (lo - span) <= value <= (hi + span) else "off track"
    p = plan if plan is not None else fnum(t.get("value"))
    if p is None:
        return "no target"
    if d == "up":
        if value >= p:
            return "on track"
        return "at risk" if value >= p - abs(p) * r else "off track"
    if value <= p:
        return "on track"
    return "at risk" if value <= p + abs(p) * r else "off track"


def fmt(v, unit):
    if v is None:
        return ""
    if unit == "percent":
        return f"{v * 100:.1f}%" if abs(v) <= 1.5 else f"{v:.1f}%"
    if abs(v) >= 1e6:
        s = f"{v / 1e6:.2f}M"
    elif abs(v) >= 1e4:
        s = f"{v / 1e3:.1f}K"
    else:
        s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{s} {unit}" if unit and unit not in ("count", "ratio") else s


def cmd_review(spec, values_path):
    try:
        with open(values_path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    except OSError as e:
        die(str(e))
    if rows and not {"kpi_id", "period", "value"} <= set(rows[0]):
        die("values CSV needs columns kpi_id,period,value[,plan]")
    series = {}
    for r in rows:
        v = fnum(r["value"])
        if v is None:
            continue
        series.setdefault(r["kpi_id"], []).append((r["period"], v, fnum(r.get("plan"))))
    order = {"off track": 0, "at risk": 1, "no data": 2, "no target": 3, "on track": 4}
    lines = []
    for k in spec["kpis"]:
        if k.get("tier") != 1:
            continue
        s = sorted(series.get(k["id"], []))
        if not s:
            lines.append((order["no data"], k, None, None, None, "no data"))
            continue
        period, v, plan = s[-1]
        prev = s[-2][1] if len(s) > 1 else None
        st = status(k, v, plan)
        lines.append((order[st], k, period, v, (prev, plan), st))
    lines.sort(key=lambda x: x[0])
    latest = max((l[2] for l in lines if l[2]), default="n/a")
    print(f"# Weekly business review - period ending {latest}")
    print()
    print(f"Spec: {spec.get('title', '')}. Statuses computed by kpi_tree.py with the spec's thresholds.")
    print()
    print("## Off track and at risk")
    print()
    print("| KPI | Period | Value | vs prior | vs plan/target | Status | Owner | Explanation | Action | Due |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    on_track = []
    for _, k, period, v, extra, st in lines:
        if st == "on track":
            on_track.append((k, period, v, extra))
            continue
        if v is None:
            print(f"| {k['name']} | | | | | {st.upper()} | {k.get('owner')} | | | |")
            continue
        prev, plan = extra
        tgt = plan if plan is not None else fnum((k.get("target") or {}).get("value"))
        vs_prior = f"{(v - prev) / abs(prev) * 100:+.1f}%" if prev not in (None, 0) else ""
        vs_plan = f"{(v - tgt) / abs(tgt) * 100:+.1f}% ({fmt(tgt, k.get('unit'))})" if tgt not in (None, 0) else ""
        print(f"| {k['name']} | {period} | {fmt(v, k.get('unit'))} | {vs_prior} | {vs_plan} | {st.upper()} | "
              f"{k.get('owner')} | | | |")
    print()
    print("## On track")
    print()
    for k, period, v, extra in on_track:
        print(f"- {k['name']}: {fmt(v, k.get('unit'))} ({period}), owner {k.get('owner')}")
    if not on_track:
        print("- none")
    print()
    print("## Decisions")
    print()
    print("| Decision | Owner | Recorded in |")
    print("|---|---|---|")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "tree"):
        s = sub.add_parser(name)
        s.add_argument("spec")
    f = sub.add_parser("freshness-sql")
    f.add_argument("spec")
    f.add_argument("--dialect", required=True, choices=["snowflake", "bigquery", "postgres", "databricks"])
    r = sub.add_parser("review")
    r.add_argument("spec")
    r.add_argument("values")
    a = ap.parse_args()
    spec = load_spec(a.spec)
    if a.cmd == "validate":
        errs, warns = validate(spec, a.spec)
        for w in warns:
            print(f"warning: {w}")
        for e in errs:
            print(f"ERROR: {e}")
        print("result:", "INVALID" if errs else "VALID")
        return 1 if errs else 0
    if a.cmd == "tree":
        return cmd_tree(spec)
    if a.cmd == "freshness-sql":
        return cmd_freshness(spec, a.dialect)
    return cmd_review(spec, a.values)


if __name__ == "__main__":
    sys.exit(main())
