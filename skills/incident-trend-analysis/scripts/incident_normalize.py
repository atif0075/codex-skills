#!/usr/bin/env python3
"""incident_normalize.py - normalize incident exports into one JSONL schema.

Read-only inputs. Python 3.8+ standard library only. No network.

Usage:
  python3 incident_normalize.py --source pagerduty --in pd.json --out incidents.jsonl
  python3 incident_normalize.py --source jira --in jira.csv --append --out incidents.jsonl
  python3 incident_normalize.py --source csv --in sheet.csv --map map.json --append --out incidents.jsonl
  python3 incident_normalize.py --validate incidents.jsonl

Sources: pagerduty, opsgenie, jira, csv (with --map). See references/incident-schema.md.

Exit codes: 0 ok, 2 usage/IO error.
"""
import argparse
import csv
import json
import sys

SEV_MAP = {
    "p1": "SEV1", "sev1": "SEV1", "critical": "SEV1", "s1": "SEV1",
    "p2": "SEV2", "sev2": "SEV2", "high": "SEV2", "s2": "SEV2",
    "p3": "SEV3", "sev3": "SEV3", "medium": "SEV3", "s3": "SEV3",
    "p4": "SEV4", "sev4": "SEV4", "low": "SEV4", "s4": "SEV4", "p5": "SEV4",
}
FIELDS = ["id", "title", "opened_at", "detected_at", "resolved_at", "severity",
          "services", "contributing_factors", "source", "summary"]


def norm_sev(v):
    if not v:
        return "UNKNOWN"
    key = str(v).strip().lower().replace(" ", "")
    return SEV_MAP.get(key, str(v).strip())


def rec(**k):
    r = {f: None for f in FIELDS}
    r["services"] = []
    r["contributing_factors"] = []
    r.update({x: v for x, v in k.items() if v is not None})
    r["severity"] = norm_sev(r.get("severity"))
    if isinstance(r["services"], str):
        r["services"] = [s.strip() for s in r["services"].split(";") if s.strip()]
    return r


def from_pagerduty(data):
    items = data.get("incidents", data) if isinstance(data, dict) else data
    for i in items:
        yield rec(id=f"pd:{i.get('id')}", title=i.get("title") or i.get("description"),
                  opened_at=i.get("created_at"),
                  detected_at=i.get("acknowledged_at") or i.get("created_at"),
                  resolved_at=i.get("resolved_at"),
                  severity=(i.get("priority") or {}).get("summary") if isinstance(i.get("priority"), dict) else i.get("priority"),
                  services=[(i.get("service") or {}).get("summary")] if isinstance(i.get("service"), dict) and i.get("service") else [],
                  source="pagerduty", summary=i.get("summary") or "")


def from_opsgenie(data):
    items = data.get("data", data) if isinstance(data, dict) else data
    for i in items:
        yield rec(id=f"og:{i.get('id')}", title=i.get("message"),
                  opened_at=i.get("createdAt"), detected_at=i.get("acknowledgedAt") or i.get("createdAt"),
                  resolved_at=i.get("closedAt"), severity=i.get("priority"),
                  services=i.get("tags") or [], source="opsgenie",
                  summary=i.get("description") or "")


def from_rows(rows, mapping, source):
    sep = mapping.get("services_sep", ";")
    for row in rows:
        def g(key):
            col = mapping.get(key)
            return row.get(col) if col else None
        svc = g("services")
        services = [s.strip() for s in svc.split(sep)] if svc else []
        yield rec(id=f"{source}:{g('id')}", title=g("title"), opened_at=g("opened_at"),
                  detected_at=g("detected_at"), resolved_at=g("resolved_at"),
                  severity=g("severity"), services=services, source=source,
                  summary=g("summary") or "")


JIRA_DEFAULT_MAP = {"id": "Issue key", "title": "Summary", "opened_at": "Created",
                    "resolved_at": "Resolved", "severity": "Priority", "services": "Component/s",
                    "summary": "Description", "services_sep": ","}


def load_input(path, source):
    if source in ("pagerduty", "opsgenie") or path.endswith(".json"):
        with open(path) as fh:
            return json.load(fh)
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def validate(path):
    total = ok_mttd = ok_mttr = with_factors = 0
    sevs, sources = {}, {}
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            total += 1
            if r.get("detected_at") and r.get("opened_at"):
                ok_mttd += 1
            if r.get("resolved_at") and (r.get("detected_at") or r.get("opened_at")):
                ok_mttr += 1
            if r.get("contributing_factors"):
                with_factors += 1
            sevs[r.get("severity")] = sevs.get(r.get("severity"), 0) + 1
            sources[r.get("source")] = sources.get(r.get("source"), 0) + 1
    print(f"records: {total}")
    print(f"  usable for MTTD: {ok_mttd} ({pct(ok_mttd, total)})")
    print(f"  usable for MTTR: {ok_mttr} ({pct(ok_mttr, total)})")
    print(f"  with contributing factors: {with_factors} ({pct(with_factors, total)})")
    print(f"  by severity: {dict(sorted(sevs.items(), key=lambda x: str(x[0])))}")
    print(f"  by source: {sources}")
    if with_factors < total:
        print("  -> classify the rest in Phase 2 before factor analysis", file=sys.stderr)
    return 0


def pct(a, b):
    return f"{100*a/b:.0f}%" if b else "n/a"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=["pagerduty", "opsgenie", "jira", "csv"])
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--out")
    ap.add_argument("--map")
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--validate")
    args = ap.parse_args()

    if args.validate:
        try:
            return validate(args.validate)
        except (OSError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    if not (args.source and args.inp and args.out):
        ap.print_usage(sys.stderr)
        return 2
    try:
        data = load_input(args.inp, args.source)
        if args.source == "pagerduty":
            recs = from_pagerduty(data)
        elif args.source == "opsgenie":
            recs = from_opsgenie(data)
        elif args.source == "jira":
            mapping = json.load(open(args.map)) if args.map else JIRA_DEFAULT_MAP
            recs = from_rows(data, mapping, "jira")
        else:
            if not args.map:
                print("error: --source csv requires --map", file=sys.stderr)
                return 2
            recs = from_rows(data, json.load(open(args.map)), "csv")
        mode = "a" if args.append else "w"
        n = 0
        with open(args.out, mode) as fh:
            for r in recs:
                fh.write(json.dumps(r) + "\n")
                n += 1
        print(f"normalized {n} records from {args.source} -> {args.out} (mode={mode})", file=sys.stderr)
        return 0
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
