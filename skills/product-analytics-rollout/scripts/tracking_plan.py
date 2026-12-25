#!/usr/bin/env python3
"""Tracking plan toolkit (stdlib only).

Subcommands
  lint      Check a tracking plan JSON for naming, dictionary, typing, ownership and PII rules.
  gen-ts    Generate a typed TypeScript tracker (events, property types, transports).
  validate  Validate captured events (JSONL from staging/QA) against the plan.
  diff      Compare two plan versions; classify changes as breaking or additive and
            suggest the version bump.

Exit codes: 0 ok, 1 bad input, 2 rule violations found (use in CI).

Plan format: see templates/tracking-plan.example.json.

Examples:
  tracking_plan.py lint --plan tracking-plan.json
  tracking_plan.py gen-ts --plan tracking-plan.json --out src/analytics/events.gen.ts
  tracking_plan.py gen-ts --plan tracking-plan.json --out src/analytics/events.gen.ts --dry-run
  tracking_plan.py validate --plan tracking-plan.json --events qa-capture.jsonl --ignore-prefix '$'
  tracking_plan.py diff --old plan-main.json --new tracking-plan.json
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict

TYPES = {"string", "number", "integer", "boolean", "datetime", "array", "object"}
SNAKE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
IRREGULAR_PAST = {"sent", "built", "paid", "read", "won", "lost", "bought", "made", "set", "shown", "seen",
                  "begun", "done", "run", "left", "found", "held", "kept", "put", "shared", "reset", "upgraded"}
PII_NAMES = re.compile(r"(^|_)(email|e_mail|phone|mobile|first_name|last_name|full_name|name|address|street|"
                       r"postcode|zip|ip|ip_address|ssn|dob|birth|password|token|card)($|_)")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I)
SEVERITY_ERROR, SEVERITY_WARN = "ERROR", "WARN"


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def lint_plan(plan, case="snake"):
    issues = []
    props = plan.get("properties", {})
    events = plan.get("events", {})
    if not events:
        issues.append((SEVERITY_ERROR, "plan", "no events defined"))
    for pname, p in props.items():
        if not SNAKE.match(pname):
            issues.append((SEVERITY_ERROR, f"property {pname}", "name is not snake_case"))
        if p.get("type") not in TYPES:
            issues.append((SEVERITY_ERROR, f"property {pname}", f"type must be one of {sorted(TYPES)}"))
        if not p.get("description"):
            issues.append((SEVERITY_WARN, f"property {pname}", "missing description"))
        if "enum" in p and (not isinstance(p["enum"], list) or not p["enum"]):
            issues.append((SEVERITY_ERROR, f"property {pname}", "enum must be a non-empty list"))
        if PII_NAMES.search(pname) and not p.get("pii"):
            issues.append((SEVERITY_ERROR, f"property {pname}", "looks like personal data; set \"pii\": true "
                                                                 "with a \"pii_handling\" note, or rename"))
        if p.get("pii") and not p.get("pii_handling"):
            issues.append((SEVERITY_ERROR, f"property {pname}", "pii property needs pii_handling (hashed, "
                                                                 "server-only, not sent to vendor ...)"))
    names = list(events)
    for ename, e in events.items():
        where = f"event {ename}"
        if not SNAKE.match(ename):
            issues.append((SEVERITY_ERROR, where, "name is not snake_case object_action"))
        parts = ename.split("_")
        if len(parts) < 2:
            issues.append((SEVERITY_ERROR, where, "needs object_action form, e.g. project_created"))
        elif not (parts[-1].endswith("ed") or parts[-1] in IRREGULAR_PAST):
            issues.append((SEVERITY_WARN, where, f"action '{parts[-1]}' is not past tense"))
        for k in ("description", "owner", "trigger"):
            if not e.get(k):
                issues.append((SEVERITY_ERROR if k != "description" else SEVERITY_WARN, where, f"missing {k}"))
        if e.get("source") not in {"client", "server", "both"}:
            issues.append((SEVERITY_ERROR, where, "source must be client, server or both"))
        for pname, spec in (e.get("properties") or {}).items():
            if pname not in props:
                issues.append((SEVERITY_ERROR, where, f"property '{pname}' not in properties dictionary"))
            if not isinstance(spec, dict) or "required" not in spec:
                issues.append((SEVERITY_ERROR, where, f"property '{pname}' must declare required true/false"))
        close = difflib.get_close_matches(ename, [n for n in names if n != ename], n=1, cutoff=0.88)
        if close and ename < close[0]:
            issues.append((SEVERITY_WARN, where, f"very similar to '{close[0]}' - duplicate?"))
    used = {p for e in events.values() for p in (e.get("properties") or {})}
    for pname in props:
        if pname not in used and not props[pname].get("global"):
            issues.append((SEVERITY_WARN, f"property {pname}", "defined but used by no event (mark global if super property)"))
    return issues


def cmd_lint(a):
    plan = load(a.plan)
    issues = lint_plan(plan)
    for sev, where, msg in sorted(issues):
        print(f"{sev:5} {where}: {msg}")
    errs = sum(1 for s, _, _ in issues if s == SEVERITY_ERROR)
    print(f"\n{len(plan.get('events', {}))} events, {len(plan.get('properties', {}))} properties; "
          f"{errs} errors, {len(issues) - errs} warnings")
    return 2 if errs else 0


def ts_type(p):
    if "enum" in p:
        return " | ".join(json.dumps(v) for v in p["enum"])
    t = p.get("type")
    return {"string": "string", "number": "number", "integer": "number", "boolean": "boolean",
            "datetime": "string", "array": "unknown[]", "object": "Record<string, unknown>"}.get(t, "unknown")


def cmd_gen_ts(a):
    plan = load(a.plan)
    errs = [i for i in lint_plan(plan) if i[0] == SEVERITY_ERROR]
    if errs and not a.force:
        print("plan has lint errors; fix them or pass --force", file=sys.stderr)
        for e in errs[:20]:
            print(" ", *e, file=sys.stderr)
        return 2
    props = plan["properties"]
    lines = [
        "// AUTO-GENERATED by tracking_plan.py gen-ts from the tracking plan. Do not edit by hand.",
        f"// Plan version: {plan.get('version', 'unversioned')}",
        "/* eslint-disable */",
        "",
        "export type EventProps = {",
    ]
    for ename, e in sorted(plan["events"].items()):
        if e.get("status") == "deprecated":
            lines.append(f"  /** @deprecated {e.get('deprecation_note', '')} */")
        lines.append(f"  /** {e.get('description', '').strip()} Trigger: {e.get('trigger', '').strip()} */")
        eprops = e.get("properties") or {}
        if not eprops:
            lines.append(f"  {ename}: Record<string, never>;")
            continue
        lines.append(f"  {ename}: {{")
        for pname, spec in sorted(eprops.items()):
            opt = "" if spec.get("required") else "?"
            desc = props.get(pname, {}).get("description", "")
            if desc:
                lines.append(f"    /** {desc} */")
            lines.append(f"    {pname}{opt}: {ts_type(props.get(pname, {}))};")
        lines.append("  };")
    lines += [
        "};",
        "",
        "export type EventName = keyof EventProps;",
        "export const EVENT_NAMES = " + json.dumps(sorted(plan["events"])) + " as const;",
        "export const PLAN_VERSION = " + json.dumps(plan.get("version", "unversioned")) + ";",
        "",
        "export interface Transport {",
        "  send(event: string, properties: Record<string, unknown>): void | Promise<void>;",
        "}",
        "",
        "type Args<E extends EventName> = Record<string, never> extends EventProps[E]",
        "  ? [properties?: EventProps[E]]",
        "  : [properties: EventProps[E]];",
        "",
        "export interface TrackerOptions {",
        "  /** properties merged into every event (e.g. app_version, platform) */",
        "  context?: () => Record<string, unknown>;",
        "  /** called when a transport throws; tracking must never break the product */",
        "  onError?: (error: unknown, event: string) => void;",
        "}",
        "",
        "export function createTracker(transports: Transport[], options: TrackerOptions = {}) {",
        "  return {",
        "    track<E extends EventName>(event: E, ...args: Args<E>): void {",
        "      const properties = { ...(options.context?.() ?? {}), ...((args[0] ?? {}) as object),",
        "        plan_version: PLAN_VERSION };",
        "      for (const t of transports) {",
        "        try {",
        "          const r = t.send(event, properties);",
        "          if (r && typeof (r as Promise<void>).catch === 'function') {",
        "            (r as Promise<void>).catch((err) => options.onError?.(err, event));",
        "          }",
        "        } catch (err) {",
        "          options.onError?.(err, event);",
        "        }",
        "      }",
        "    },",
        "  };",
        "}",
        "",
        "/** In-memory transport for tests and QA capture (Playwright can read globalThis.__trackLog). */",
        "export function memoryTransport(target: unknown[] = ((globalThis as any).__trackLog ??= [])): Transport {",
        "  return { send: (event, properties) => { target.push({ event, properties, timestamp: new Date().toISOString() }); } };",
        "}",
        "",
    ]
    src = "\n".join(lines)
    if a.dry_run:
        print(src)
        return 0
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(src)
    print(f"wrote {a.out} ({len(plan['events'])} events)")
    return 0


def type_ok(value, p):
    t = p.get("type")
    if value is None:
        return False
    if "enum" in p:
        return value in p["enum"]
    if t == "string" or t == "datetime":
        return isinstance(value, str)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "array":
        return isinstance(value, list)
    if t == "object":
        return isinstance(value, dict)
    return True


def cmd_validate(a):
    plan = load(a.plan)
    props, events = plan["properties"], plan["events"]
    globals_ = {k for k, v in props.items() if v.get("global")}
    ignore = set(a.ignore_prop) | {"plan_version"}
    problems = defaultdict(Counter)
    seen = Counter()
    last = {}
    n = 0
    with open(a.events, encoding="utf-8") as fh:
        for ln, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                problems["(file)"][f"line {ln}: not JSON"] += 1
                continue
            if obj.get("type") not in (None, "track"):
                continue  # Segment identify/page/group calls
            name = obj.get(a.event_key)
            if name is None:
                continue
            if any(name.startswith(pfx) for pfx in a.ignore_prefix):
                continue
            n += 1
            seen[name] += 1
            pr = obj.get(a.props_key) or {}
            if name not in events:
                problems[name]["event not in plan"] += 1
                continue
            spec = events[name].get("properties") or {}
            if events[name].get("status") == "deprecated":
                problems[name]["deprecated event still firing"] += 1
            for pname, ps in spec.items():
                if ps.get("required") and pname not in pr:
                    problems[name][f"missing required '{pname}'"] += 1
                elif pname in pr and not type_ok(pr[pname], props.get(pname, {})):
                    problems[name][f"'{pname}' bad value/type: {str(pr[pname])[:40]!r}"] += 1
            for pname, val in pr.items():
                if pname in spec or pname in globals_ or pname in ignore or any(pname.startswith(x) for x in a.ignore_prefix):
                    continue
                problems[name][f"unexpected property '{pname}'"] += 1
            for pname, val in pr.items():
                if isinstance(val, str) and EMAIL_RE.search(val) and not props.get(pname, {}).get("pii"):
                    problems[name][f"email-like value in '{pname}'"] += 1
            sig = (name, json.dumps({k: v for k, v in pr.items() if k not in ("timestamp", "time")}, sort_keys=True))
            ts = obj.get("timestamp") or ""
            if last.get(sig) == ts[:19] and ts:
                problems[name]["possible double fire (identical event within the same second)"] += 1
            last[sig] = ts[:19]
    print(f"# Event validation: {n} track events, {len(seen)} distinct\n")
    errors = 0
    for name in sorted(problems):
        for msg, cnt in problems[name].most_common():
            errors += cnt
            print(f"FAIL {name}: {msg} (x{cnt})")
    active = [e for e, v in events.items() if v.get("status", "active") == "active"]
    missing = [e for e in active if e not in seen]
    print(f"\ncoverage: {len(active) - len(missing)}/{len(active)} active plan events observed")
    for e in missing:
        print(f"  not observed: {e}  (trigger: {events[e].get('trigger', '')})")
    if a.require_coverage and missing:
        errors += len(missing)
    print(f"\nresult: {'PASS' if errors == 0 else 'FAIL'} ({errors} problems)")
    return 2 if errors else 0


def cmd_diff(a):
    old, new = load(a.old), load(a.new)
    breaking, additive, notes = [], [], []
    oe, ne = old.get("events", {}), new.get("events", {})
    op, np_ = old.get("properties", {}), new.get("properties", {})
    for e in oe:
        if e not in ne:
            breaking.append(f"event removed: {e} (deprecate first, remove after a release cycle)")
    for e in ne:
        if e not in oe:
            additive.append(f"event added: {e}")
            continue
        o, n = oe[e].get("properties") or {}, ne[e].get("properties") or {}
        for p in o:
            if p not in n:
                breaking.append(f"{e}: property removed '{p}'")
        for p, s in n.items():
            if p not in o:
                (breaking if s.get("required") else additive).append(
                    f"{e}: property added '{p}'" + (" as required" if s.get("required") else ""))
            elif s.get("required") and not o[p].get("required"):
                breaking.append(f"{e}: '{p}' became required")
        if oe[e].get("status") != ne[e].get("status"):
            notes.append(f"{e}: status {oe[e].get('status', 'active')} -> {ne[e].get('status', 'active')}")
    for p in op:
        if p in np_:
            if op[p].get("type") != np_[p].get("type"):
                breaking.append(f"property '{p}' type {op[p].get('type')} -> {np_[p].get('type')}")
            oen, nen = set(op[p].get("enum", [])), set(np_[p].get("enum", []))
            if oen - nen:
                breaking.append(f"property '{p}' enum values removed: {sorted(oen - nen)}")
            if nen - oen:
                additive.append(f"property '{p}' enum values added: {sorted(nen - oen)}")
    for title, items in (("BREAKING", breaking), ("ADDITIVE", additive), ("NOTES", notes)):
        if items:
            print(f"## {title}")
            for i in items:
                print(f"- {i}")
            print()
    bump = "major" if breaking else ("minor" if additive else "patch")
    print(f"suggested version bump: {bump} (old {old.get('version')} -> new {new.get('version')})")
    if a.fail_on_breaking and breaking:
        return 2
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("lint")
    l.add_argument("--plan", required=True)
    g = sub.add_parser("gen-ts")
    g.add_argument("--plan", required=True)
    g.add_argument("--out", default="events.gen.ts")
    g.add_argument("--dry-run", action="store_true", help="print instead of writing")
    g.add_argument("--force", action="store_true", help="generate despite lint errors")
    v = sub.add_parser("validate")
    v.add_argument("--plan", required=True)
    v.add_argument("--events", required=True, help="JSONL of captured events")
    v.add_argument("--event-key", default="event")
    v.add_argument("--props-key", default="properties")
    v.add_argument("--ignore-prefix", action="append", default=[], help="skip events/props with this prefix, e.g. $")
    v.add_argument("--ignore-prop", action="append", default=[], help="vendor/context props to ignore")
    v.add_argument("--require-coverage", action="store_true", help="fail if an active event was never observed")
    d = sub.add_parser("diff")
    d.add_argument("--old", required=True)
    d.add_argument("--new", required=True)
    d.add_argument("--fail-on-breaking", action="store_true")
    a = ap.parse_args()
    try:
        return {"lint": cmd_lint, "gen-ts": cmd_gen_ts, "validate": cmd_validate, "diff": cmd_diff}[a.cmd](a)
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
