#!/usr/bin/env python3
"""Validate data contracts, detect breaking changes, and check produced data against a contract.

Subcommands:
  validate CONTRACT                 lint a contract file
  diff OLD NEW [--allow-major] [--strict]
                                    list changes between two versions; exit 1 on breaking
                                    changes without a major version bump
  check-sample CONTRACT DATA        check a CSV or JSONL sample against fields, semantics

Contracts may be .json (stdlib only) or .yaml/.yml (requires PyYAML: pip install pyyaml).
Read-only: never writes anything except to stdout/stderr.

Exit codes: 0 ok, 1 contract violation / breaking change, 2 usage or input error.
"""
import argparse
import csv
import json
import re
import sys
from datetime import date, datetime

TYPES = {"string", "integer", "number", "boolean", "timestamp", "date", "object", "array"}
OPS = {
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
}


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def load_contract(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        die(f"cannot read {path}: {e}")
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml  # type: ignore
        except ImportError:
            die("YAML contracts need PyYAML (pip install pyyaml), or convert the contract to .json")
        data = yaml.safe_load(text)
    else:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            die(f"{path} is not valid JSON: {e}")
    if not isinstance(data, dict):
        die(f"{path}: top level must be a mapping")
    return data


def parse_semver(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(v or ""))
    return tuple(int(x) for x in m.groups()) if m else None


# ---------------------------------------------------------------- validate
def validate(c):
    errs, warns = [], []
    for key in ("contract", "version", "owner", "fields"):
        if key not in c:
            errs.append(f"missing top-level key '{key}'")
    if "version" in c and not parse_semver(c["version"]):
        errs.append(f"version '{c.get('version')}' is not semver MAJOR.MINOR.PATCH")
    owner = c.get("owner") or {}
    if not isinstance(owner, dict) or not owner.get("team") or not owner.get("contact"):
        errs.append("owner needs 'team' and 'contact'")
    if not c.get("consumers"):
        warns.append("no consumers listed: who would be harmed by a breaking change?")
    fields = c.get("fields") or []
    names = set()
    for i, f in enumerate(fields):
        n = f.get("name")
        if not n:
            errs.append(f"fields[{i}] has no name")
            continue
        if n in names:
            errs.append(f"duplicate field '{n}'")
        names.add(n)
        if f.get("type") not in TYPES:
            errs.append(f"field '{n}': type '{f.get('type')}' not in {sorted(TYPES)}")
        if "required" not in f:
            warns.append(f"field '{n}': 'required' not set (defaults to false)")
        if "pattern" in f:
            try:
                re.compile(f["pattern"])
            except re.error as e:
                errs.append(f"field '{n}': bad pattern: {e}")
        if ("min" in f or "max" in f) and f.get("type") not in ("integer", "number"):
            errs.append(f"field '{n}': min/max only valid for integer/number")
    for pk in c.get("primary_key") or []:
        if pk not in names:
            errs.append(f"primary_key '{pk}' is not a declared field")
    for s in c.get("semantics") or []:
        kind = s.get("kind")
        if kind == "compare":
            if s.get("op") not in OPS:
                errs.append(f"semantic '{s.get('name')}': op must be one of {sorted(OPS)}")
            for side in ("left", "right"):
                v = s.get(side)
                if isinstance(v, str) and v not in names:
                    errs.append(f"semantic '{s.get('name')}': {side} '{v}' not a declared field")
        elif kind == "required_when":
            w = s.get("when") or {}
            if w.get("field") not in names:
                errs.append(f"semantic '{s.get('name')}': when.field not declared")
            for t in s.get("then_required") or []:
                if t not in names:
                    errs.append(f"semantic '{s.get('name')}': then_required '{t}' not declared")
        else:
            errs.append(f"semantic '{s.get('name')}': unknown kind '{kind}'")
    sl = c.get("service_levels") or {}
    fr = sl.get("freshness")
    if fr and fr.get("timestamp_field") not in names:
        errs.append("service_levels.freshness.timestamp_field is not a declared field")
    if not sl:
        warns.append("no service_levels: freshness and volume will not be monitored")
    return errs, warns


# ---------------------------------------------------------------- diff
def diff(old, new, allow_enum_additions=False):
    breaking, safe = [], []
    of = {f["name"]: f for f in old.get("fields", [])}
    nf = {f["name"]: f for f in new.get("fields", [])}
    for name in sorted(set(of) - set(nf)):
        breaking.append(f"field '{name}' removed")
    for name in sorted(set(nf) - set(of)):
        safe.append(f"field '{name}' added ({'required' if nf[name].get('required') else 'optional'})")
    for name in sorted(set(of) & set(nf)):
        a, b = of[name], nf[name]
        if a.get("type") != b.get("type"):
            breaking.append(f"field '{name}' type {a.get('type')} -> {b.get('type')}")
        if a.get("required") and not b.get("required"):
            breaking.append(f"field '{name}' became nullable")
        elif not a.get("required") and b.get("required"):
            safe.append(f"field '{name}' became required")
        if a.get("unique") and not b.get("unique"):
            breaking.append(f"field '{name}' no longer unique")
        ae, be = set(a.get("enum") or []), set(b.get("enum") or [])
        if a.get("enum") is not None and b.get("enum") is None:
            breaking.append(f"field '{name}' enum constraint removed")
        elif ae or be:
            added, removed = be - ae, ae - be
            if added and a.get("enum") is not None:
                msg = f"field '{name}' enum values added: {sorted(added)}"
                (safe if allow_enum_additions else breaking).append(msg)
            if removed:
                safe.append(f"field '{name}' enum values removed: {sorted(removed)}")
        for bound, looser in (("min", lambda x, y: y < x), ("max", lambda x, y: y > x)):
            if bound in a:
                if bound not in b:
                    breaking.append(f"field '{name}' {bound} removed")
                elif looser(a[bound], b[bound]):
                    breaking.append(f"field '{name}' {bound} loosened {a[bound]} -> {b[bound]}")
                elif a[bound] != b[bound]:
                    safe.append(f"field '{name}' {bound} tightened {a[bound]} -> {b[bound]}")
        if a.get("pattern") != b.get("pattern") and "pattern" in a:
            breaking.append(f"field '{name}' pattern changed")
        if not a.get("deprecated") and b.get("deprecated"):
            safe.append(f"field '{name}' deprecated")
    if (old.get("primary_key") or []) != (new.get("primary_key") or []):
        breaking.append(f"primary_key {old.get('primary_key')} -> {new.get('primary_key')}")
    os_ = {s.get("name"): s for s in old.get("semantics") or []}
    ns_ = {s.get("name"): s for s in new.get("semantics") or []}
    for n in sorted(set(os_) - set(ns_)):
        breaking.append(f"semantic rule '{n}' removed")
    for n in sorted(set(os_) & set(ns_)):
        if float(ns_[n].get("tolerance_pct", 0)) > float(os_[n].get("tolerance_pct", 0)):
            breaking.append(f"semantic rule '{n}' tolerance raised")
    for n in sorted(set(ns_) - set(os_)):
        safe.append(f"semantic rule '{n}' added")
    ofr = ((old.get("service_levels") or {}).get("freshness") or {}).get("max_delay_minutes")
    nfr = ((new.get("service_levels") or {}).get("freshness") or {}).get("max_delay_minutes")
    if ofr is not None and (nfr is None or nfr > ofr):
        breaking.append(f"freshness max_delay_minutes {ofr} -> {nfr}")
    return breaking, safe


# ---------------------------------------------------------------- check-sample
def read_rows(path):
    if path.endswith((".jsonl", ".ndjson")):
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line), False
                    except json.JSONDecodeError as e:
                        die(f"{path}:{i} invalid JSON: {e}")
    elif path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for r in data if isinstance(data, list) else [data]:
            yield r, False
    else:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                yield {k: (None if v == "" else v) for k, v in r.items()}, True


def coerce(value, typ, from_csv):
    """Return (ok, python_value)."""
    if value is None:
        return True, None
    try:
        if typ == "string":
            return isinstance(value, str), value
        if typ == "integer":
            if from_csv:
                return bool(re.fullmatch(r"-?\d+", value.strip())), int(value) if re.fullmatch(r"-?\d+", value.strip()) else None
            return isinstance(value, int) and not isinstance(value, bool), value
        if typ == "number":
            if from_csv:
                return True, float(value)
            return isinstance(value, (int, float)) and not isinstance(value, bool), value
        if typ == "boolean":
            if from_csv:
                v = value.strip().lower()
                return v in ("true", "false", "1", "0", "t", "f"), v in ("true", "1", "t")
            return isinstance(value, bool), value
        if typ == "timestamp":
            s = str(value).replace("Z", "+00:00")
            return True, datetime.fromisoformat(s)
        if typ == "date":
            return True, date.fromisoformat(str(value))
        if typ == "object":
            return isinstance(value, dict) or from_csv, value
        if typ == "array":
            return isinstance(value, list) or from_csv, value
    except (ValueError, TypeError):
        return False, None
    return False, None


def check_sample(c, path, max_report):
    fields = {f["name"]: f for f in c.get("fields", [])}
    violations = {}
    examples = {}
    seen = {n: set() for n, f in fields.items() if f.get("unique")}
    rows = 0

    def hit(rule, rownum, detail):
        violations[rule] = violations.get(rule, 0) + 1
        ex = examples.setdefault(rule, [])
        if len(ex) < max_report:
            ex.append(f"row {rownum}: {detail}")

    sems = c.get("semantics") or []
    for rows, (raw, from_csv) in enumerate(read_rows(path), 1):
        typed = {}
        for name, f in fields.items():
            present = name in raw
            v = raw.get(name)
            if f.get("required") and (not present or v is None):
                hit(f"{name}.required", rows, "null or missing")
                continue
            ok, pv = coerce(v, f.get("type"), from_csv)
            if not ok:
                hit(f"{name}.type", rows, f"{v!r} is not {f.get('type')}")
                continue
            typed[name] = pv
            if pv is None:
                continue
            if "enum" in f and pv not in f["enum"]:
                hit(f"{name}.enum", rows, f"{pv!r} not in enum")
            if "min" in f and pv < f["min"]:
                hit(f"{name}.min", rows, f"{pv} < {f['min']}")
            if "max" in f and pv > f["max"]:
                hit(f"{name}.max", rows, f"{pv} > {f['max']}")
            if "pattern" in f and not re.fullmatch(f["pattern"], str(pv)):
                hit(f"{name}.pattern", rows, f"{pv!r} does not match")
            if name in seen:
                key = str(pv)
                if key in seen[name]:
                    hit(f"{name}.unique", rows, f"duplicate {pv!r}")
                seen[name].add(key)
        for s in sems:
            if s.get("kind") == "compare":
                l = typed.get(s["left"])
                r = s["right"]
                r = typed.get(r) if isinstance(r, str) else r
                if l is not None and r is not None and not OPS[s["op"]](l, r):
                    hit(f"semantic.{s['name']}", rows, f"{s['left']}={l} {s['op']} {s['right']}={r} is false")
            elif s.get("kind") == "required_when":
                w = s["when"]
                if typed.get(w["field"]) in w.get("in", []):
                    for t in s.get("then_required", []):
                        if typed.get(t) is None:
                            hit(f"semantic.{s['name']}", rows, f"{t} null when {w['field']}={typed.get(w['field'])}")
    tolerances = {f"semantic.{s['name']}": float(s.get("tolerance_pct", 0)) for s in sems}
    failed = []
    print(f"rows checked: {rows}")
    for rule in sorted(violations):
        pct = 100.0 * violations[rule] / rows if rows else 0.0
        tol = tolerances.get(rule, 0.0)
        status = "FAIL" if pct > tol else "within tolerance"
        if pct > tol:
            failed.append(rule)
        print(f"  {rule}: {violations[rule]} ({pct:.3f}%, tolerance {tol}%) {status}")
        for e in examples[rule]:
            print(f"      {e}")
    if rows == 0:
        print("  no rows in sample: cannot assert anything", file=sys.stderr)
        return 1
    print("result:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="lint a contract")
    v.add_argument("contract")
    d = sub.add_parser("diff", help="breaking-change detection between two contract versions")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--allow-major", action="store_true", help="exit 0 when breaking changes come with a major version bump")
    d.add_argument("--strict", action="store_true", help="exit 1 on any breaking change regardless of version")
    d.add_argument("--allow-enum-additions", action="store_true", help="treat new enum values as non-breaking")
    s = sub.add_parser("check-sample", help="check CSV/JSONL/JSON data against a contract")
    s.add_argument("contract")
    s.add_argument("data")
    s.add_argument("--max-report", type=int, default=5, help="examples to print per rule")
    args = ap.parse_args()

    if args.cmd == "validate":
        c = load_contract(args.contract)
        errs, warns = validate(c)
        for w in warns:
            print(f"warning: {w}")
        for e in errs:
            print(f"ERROR: {e}")
        print("result:", "INVALID" if errs else "VALID")
        return 1 if errs else 0

    if args.cmd == "diff":
        old, new = load_contract(args.old), load_contract(args.new)
        breaking, safe = diff(old, new, args.allow_enum_additions)
        ov, nv = parse_semver(old.get("version")), parse_semver(new.get("version"))
        print(f"version: {old.get('version')} -> {new.get('version')}")
        for b in breaking:
            print(f"BREAKING: {b}")
        for s_ in safe:
            print(f"non-breaking: {s_}")
        if (breaking or safe) and ov and nv and nv <= ov:
            print("ERROR: contract changed but version was not incremented")
            return 1
        if not breaking:
            print("result: no breaking changes")
            return 0
        major_bumped = bool(ov and nv and nv[0] > ov[0])
        if args.strict:
            print("result: breaking changes (strict mode)")
            return 1
        if major_bumped and args.allow_major:
            print("result: breaking changes with major version bump - consumers must sign off")
            return 0
        print("result: breaking changes without major version bump" if not major_bumped
              else "result: breaking changes (pass --allow-major to accept with the bump)")
        return 1

    if args.cmd == "check-sample":
        c = load_contract(args.contract)
        errs, _ = validate(c)
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            die("contract is invalid; fix it before checking data")
        return check_sample(c, args.data, args.max_report)
    return 2


if __name__ == "__main__":
    sys.exit(main())
