#!/usr/bin/env python3
"""Feature flag inventory, staleness scoring and a CI guardrail. Stdlib only, read-only.

Subcommands:
  scan    find flag keys referenced in code (built-in patterns for common SDKs plus
          --pattern regexes with one capture group for the key); writes refs JSON
  score   join code refs with a provider export (CSV or JSON), score staleness, and
          classify each flag; writes CSV and prints a markdown table
  guard   CI check against a flag registry: every key in code must be registered with
          owner, type and expiry; expired temporary flags fail the build

Provider export columns (rename with --map provider_col=our_col):
  key, created, last_modified, last_evaluated, type, archived, owner,
  on (true/false per environment you pass), served (the single variation served to
  everyone, empty if mixed), rollout (percent of traffic on the "new" variation)
Dates: ISO 8601 or epoch milliseconds/seconds.

Examples:
  flag_inventory.py scan --root . --out flag-refs.json
  flag_inventory.py scan --root . --pattern "featureEnabled\\(\\s*['\\"]([\\w.-]+)['\\"]" --out flag-refs.json
  flag_inventory.py score --refs flag-refs.json --provider ld-prod.json --map creationDate=created \\
      --map _maintainer=owner --out flag-inventory.csv
  flag_inventory.py guard --refs flag-refs.json --registry flags.registry.json

Exit codes: 0 ok, 1 guard failures, 2 usage error.
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone, date

SKIP = {".git", "node_modules", "dist", "build", "vendor", ".venv", "venv", "__pycache__", "coverage", ".next", "target"}
EXTS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".rb", ".go", ".java", ".kt", ".cs", ".php", ".swift",
        ".scala", ".ex", ".exs", ".vue", ".svelte", ".dart", ".rs"}
Q = r"""['"`]([A-Za-z0-9_.:\-]+)['"`]"""
BUILTIN = {
    "launchdarkly": r"\b(?:variation|variationDetail|boolVariation|stringVariation|numberVariation|jsonVariation|"
                    r"BoolVariation|StringVariation|IntVariation|Float64Variation|JSONVariation|bool_variation|"
                    r"string_variation|BoolVariationDetail)\s*\(\s*" + Q,
    "unleash": r"\b(?:isEnabled|is_enabled|IsEnabled|useFlag|useVariant|getVariant|get_variant)\s*\(\s*" + Q,
    "openfeature": r"\bget(?:Boolean|String|Number|Integer|Double|Object)(?:Value|Details)\s*\(\s*" + Q,
    "growthbook": r"\b(?:isOn|isOff|getFeatureValue|evalFeature|useFeatureIsOn|useFeatureValue|useFeature)\s*\(\s*" + Q,
    "posthog": r"\b(?:isFeatureEnabled|getFeatureFlag|getFeatureFlagPayload|useFeatureFlagEnabled|useFeatureFlagVariantKey|"
               r"feature_enabled|get_feature_flag)\s*\(\s*(?:[^,()]+,\s*)?" + Q,
    "statsig": r"\b(?:checkGate|check_gate|getExperiment|get_experiment|useGate|useExperiment)\s*\(\s*(?:[^,()]+,\s*)?" + Q,
    "split": r"\bgetTreatments?(?:WithConfig)?\s*\(\s*[^,()]+,\s*" + Q,
    "flagsmith": r"\b(?:hasFeature|has_feature|isFeatureEnabled|is_feature_enabled|getFeatureValue|get_feature_value)\s*\(\s*" + Q,
}
TEMPORARY_TYPES = {"release", "experiment", "temporary", ""}


def scan(root, patterns, exclude):
    rx = {name: re.compile(p) for name, p in patterns.items()}
    refs = defaultdict(list)
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        for f in files:
            if os.path.splitext(f)[1] not in EXTS:
                continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if any(re.search(e, rel) for e in exclude):
                continue
            try:
                lines = open(p, errors="replace").read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                for name, r in rx.items():
                    for m in r.finditer(line):
                        key = m.group(m.lastindex or 1)
                        refs[key].append({"file": rel, "line": i, "sdk": name,
                                          "test": bool(re.search(r"(test|spec|__tests__|fixtures?)", rel))})
    return dict(refs)


def parse_date(v):
    if v in (None, "", "null"):
        return None
    if isinstance(v, (int, float)) or re.fullmatch(r"\d{10,13}", str(v)):
        n = float(v)
        return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, tz=timezone.utc)
    s = str(v).replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes", "on")


def load_provider(path, mapping):
    if path.endswith(".json"):
        data = json.load(open(path))
        if isinstance(data, dict):
            data = data.get("items") or data.get("features") or data.get("flags") or list(data.values())
        rows = [r for r in data if isinstance(r, dict)]
    else:
        rows = list(csv.DictReader(open(path, newline="")))
    out = {}
    for r in rows:
        r = {mapping.get(k, k): v for k, v in r.items()}
        if r.get("key"):
            out[str(r["key"])] = r
    return out


def score_flag(key, refs, prov, now, args):
    code = refs.get(key, [])
    code_nontest = [r for r in code if not r["test"]]
    reasons, score = [], 0
    if prov is None:
        return 0, "INVESTIGATE: in code, not in provider", ["code references a key the provider does not have; SDK serves its default"]
    ftype = str(prov.get("type", "")).lower()
    if truthy(prov.get("archived", "")):
        if code_nontest:
            return 90, "REMOVE CODE (archived in provider)", ["archived in provider but still referenced"]
        return 0, "DONE", ["archived, no code refs"]
    created = parse_date(prov.get("created"))
    modified = parse_date(prov.get("last_modified"))
    evaluated = parse_date(prov.get("last_evaluated"))
    age = (now - created).days if created else None
    idle = (now - modified).days if modified else None
    unseen = (now - evaluated).days if evaluated else None
    served = str(prov.get("served", "")).strip()
    rollout = prov.get("rollout")
    try:
        rollout = float(rollout) if rollout not in (None, "") else None
    except ValueError:
        rollout = None
    fully = bool(served) or rollout in (0.0, 100.0)
    if age is not None and age > args.max_age_days:
        score += 20
        reasons.append("age %dd" % age)
    if fully:
        score += 30
        reasons.append("single variation served (%s)" % (served or "%g%%" % rollout))
    if idle is not None and idle > args.idle_days:
        score += 15
        reasons.append("unchanged %dd" % idle)
    if evaluated is None and "last_evaluated" in prov:
        score += 25
        reasons.append("never evaluated")
    elif unseen is not None and unseen > args.unseen_days:
        score += 25
        reasons.append("not evaluated for %dd" % unseen)
    if not code_nontest:
        score += 30
        reasons.append("no non-test code refs")
    if ftype and ftype not in TEMPORARY_TYPES:
        reasons.append("type=%s (long-lived by design)" % ftype)
        return min(score, 20), "KEEP (permanent type; review owner)", reasons
    score = min(score, 100)
    if not code_nontest:
        action = "REMOVE FROM PROVIDER (no code refs)"
    elif fully and (idle is None or idle > args.idle_days):
        action = "REMOVE CODE (keep %s branch)" % (served or ("new" if rollout == 100.0 else "old"))
    elif score >= 50:
        action = "INVESTIGATE (likely stale)"
    else:
        action = "KEEP (active)"
    return score, action, reasons


def cmd_scan(a):
    patterns = {} if a.no_builtin else dict(BUILTIN)
    for i, p in enumerate(a.pattern):
        try:
            re.compile(p)
        except re.error as exc:
            print("error: bad --pattern %r: %s" % (p, exc), file=sys.stderr)
            return 2
        patterns["custom%d" % i] = p
    refs = scan(a.root, patterns, a.exclude)
    with open(a.out, "w") as fh:
        json.dump({"root": a.root, "scanned": date.today().isoformat(), "refs": refs}, fh, indent=1)
    nrefs = sum(len(v) for v in refs.values())
    print("found %d flag keys, %d references -> %s" % (len(refs), nrefs, a.out))
    for k, v in sorted(refs.items(), key=lambda kv: -len(kv[1]))[: a.top]:
        files = sorted({r["file"] for r in v})
        print("  %-40s %3d refs in %d files (%s)" % (k, len(v), len(files), ", ".join(files[:3]) + (" ..." if len(files) > 3 else "")))
    return 0


def cmd_score(a):
    refs = json.load(open(a.refs))["refs"]
    mapping = {}
    for m in a.map:
        if "=" not in m:
            print("error: --map must be provider_col=our_col", file=sys.stderr)
            return 2
        k, v = m.split("=", 1)
        mapping[k] = v
    prov = load_provider(a.provider, mapping) if a.provider else {}
    now = datetime.now(timezone.utc)
    rows = []
    for key in sorted(set(refs) | set(prov)):
        s, action, reasons = score_flag(key, refs, prov.get(key) if a.provider else {}, now, a)
        code = refs.get(key, [])
        rows.append({"key": key, "score": s, "action": action, "reasons": "; ".join(reasons),
                     "code_refs": len([r for r in code if not r["test"]]), "test_refs": len([r for r in code if r["test"]]),
                     "files": " ".join(sorted({r["file"] for r in code}))[:500],
                     "owner": (prov.get(key) or {}).get("owner", ""), "type": (prov.get(key) or {}).get("type", "")})
    rows.sort(key=lambda r: (-r["score"], r["key"]))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["key"])
        w.writeheader()
        w.writerows(rows)
    counts = defaultdict(int)
    for r in rows:
        counts[r["action"].split(" (")[0]] += 1
    print("flags: %d (code keys %d, provider keys %d) -> %s\n" % (len(rows), len(refs), len(prov), a.out))
    print("| Action | Flags |\n|---|---|")
    for k, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print("| %s | %d |" % (k, n))
    print("\n| Score | Flag | Action | Code refs | Owner | Reasons |\n|---|---|---|---|---|---|")
    for r in rows[: a.top]:
        print("| %d | `%s` | %s | %d | %s | %s |" % (r["score"], r["key"], r["action"], r["code_refs"], r["owner"], r["reasons"]))
    return 0


def cmd_guard(a):
    refs = json.load(open(a.refs))["refs"]
    reg = json.load(open(a.registry)).get("flags", {})
    today = date.today()
    errors, warnings = [], []
    for key, rr in sorted(refs.items()):
        where = "%s:%d" % (rr[0]["file"], rr[0]["line"])
        entry = reg.get(key)
        if not entry:
            errors.append("%s: flag used in code but not in %s (%s)" % (key, a.registry, where))
            continue
        for field in ("owner", "type"):
            if not entry.get(field):
                errors.append("%s: missing '%s' in registry" % (key, field))
        ftype = str(entry.get("type", "")).lower()
        if ftype in ("release", "experiment", "temporary"):
            exp = entry.get("expires")
            if not exp:
                errors.append("%s: temporary flag (%s) has no 'expires' date" % (key, ftype))
                continue
            try:
                exp_d = date.fromisoformat(exp)
            except ValueError:
                errors.append("%s: expires '%s' is not YYYY-MM-DD" % (key, exp))
                continue
            overdue = (today - exp_d).days
            if overdue > a.grace_days:
                errors.append("%s: expired %s (%d days ago), owner %s; remove it or extend with a reason" % (key, exp, overdue, entry.get("owner")))
            elif overdue >= -a.warn_days:
                warnings.append("%s: expires %s, owner %s" % (key, exp, entry.get("owner")))
    for key in sorted(set(reg) - set(refs)):
        warnings.append("%s: in registry but not found in code (remove the entry once provider cleanup is done)" % key)
    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)
    print("guard: %d errors, %d warnings, %d flags in code, %d in registry" % (len(errors), len(warnings), len(refs), len(reg)))
    return 1 if errors else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--root", default=".")
    s.add_argument("--out", required=True)
    s.add_argument("--pattern", action="append", default=[], help="regex with one capture group for the flag key")
    s.add_argument("--no-builtin", action="store_true", help="only use --pattern regexes")
    s.add_argument("--exclude", action="append", default=[], help="regex of paths to skip")
    s.add_argument("--top", type=int, default=25)
    c = sub.add_parser("score")
    c.add_argument("--refs", required=True)
    c.add_argument("--provider", help="provider export (.json or .csv); omit to score from code only")
    c.add_argument("--map", action="append", default=[], help="rename provider column: provider_col=our_col")
    c.add_argument("--out", required=True)
    c.add_argument("--max-age-days", type=int, default=90)
    c.add_argument("--idle-days", type=int, default=30)
    c.add_argument("--unseen-days", type=int, default=30)
    c.add_argument("--top", type=int, default=40)
    g = sub.add_parser("guard")
    g.add_argument("--refs", required=True)
    g.add_argument("--registry", required=True)
    g.add_argument("--grace-days", type=int, default=14, help="days past expiry before the build fails")
    g.add_argument("--warn-days", type=int, default=14, help="warn this many days before expiry")
    a = ap.parse_args()
    return {"scan": cmd_scan, "score": cmd_score, "guard": cmd_guard}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
