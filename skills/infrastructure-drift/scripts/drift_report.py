#!/usr/bin/env python3
"""Summarise drift and pending changes from a Terraform/OpenTofu JSON plan.

Usage:
    terraform plan -refresh-only -out=drift.tfplan     # or a normal plan
    terraform show -json drift.tfplan > drift.json
    python3 scripts/drift_report.py drift.json
    python3 scripts/drift_report.py drift.json --markdown > drift.md
    tofu show -json plan.out | python3 scripts/drift_report.py -

Reads `resource_drift` (changes made outside IaC, detected during refresh) and
`resource_changes` (what apply would do). For each drifted resource it lists
the attributes whose values differ. Sensitive values are masked.

Exit codes: 0 no drift and no changes, 2 drift or changes found, 1 bad input.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys

MAX_VALUE = 80


def flatten(value, prefix=""):
    """Yield (path, leaf) pairs for nested dicts and lists."""
    if isinstance(value, dict):
        if not value:
            yield prefix, {}
        for k, v in value.items():
            yield from flatten(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(value, list):
        if not value:
            yield prefix, []
        for i, v in enumerate(value):
            yield from flatten(v, f"{prefix}[{i}]")
    else:
        yield prefix, value


def is_sensitive(mask, path: str) -> bool:
    """Walk the before/after_sensitive mask along a flattened path."""
    node = mask
    for part in path.replace("[", ".[").split("."):
        if node is True:
            return True
        if not part:
            continue
        if part.startswith("[") and isinstance(node, list):
            idx = int(part[1:-1])
            node = node[idx] if idx < len(node) else False
        elif isinstance(node, dict):
            node = node.get(part, False)
        else:
            return False
    return node is True


def short(v) -> str:
    text = json.dumps(v, sort_keys=True) if not isinstance(v, str) else v
    return text if len(text) <= MAX_VALUE else text[: MAX_VALUE - 3] + "..."


def diff_attrs(change: dict) -> list[tuple[str, str, str]]:
    before = dict(flatten(change.get("before") or {}))
    after = dict(flatten(change.get("after") or {}))
    unknown = dict(flatten(change.get("after_unknown") or {}))
    sens_b = change.get("before_sensitive") or {}
    sens_a = change.get("after_sensitive") or {}
    rows = []
    for path in sorted(set(before) | set(after)):
        b, a = before.get(path), after.get(path)
        if b == a:
            continue
        if unknown.get(path) is True:
            a_txt = "(known after apply)"
        elif is_sensitive(sens_a, path):
            a_txt = "(sensitive)"
        else:
            a_txt = short(a) if path in after else "(removed)"
        b_txt = "(sensitive)" if is_sensitive(sens_b, path) else (short(b) if path in before else "(absent)")
        rows.append((path, b_txt, a_txt))
    return rows


def label(actions: list[str]) -> str:
    if actions == ["delete", "create"] or actions == ["create", "delete"]:
        return "replace"
    return "+".join(actions)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", help="output of `terraform show -json <planfile>`, or - for stdin")
    ap.add_argument("--markdown", action="store_true", help="emit a Markdown report")
    args = ap.parse_args()
    try:
        plan = json.load(sys.stdin if args.plan == "-" else open(args.plan, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read plan JSON: {exc}", file=sys.stderr)
        return 1
    if "resource_changes" not in plan and "resource_drift" not in plan:
        print("error: no resource_changes or resource_drift keys; pass `terraform show -json <planfile>` output, not `terraform plan -json` logs", file=sys.stderr)
        return 1

    md = args.markdown
    drift = [d for d in plan.get("resource_drift", []) if d.get("change", {}).get("actions") != ["no-op"]]
    changes = [c for c in plan.get("resource_changes", []) if c.get("change", {}).get("actions") not in (["no-op"], ["read"])]

    print("## Drift (changed outside IaC)\n" if md else f"DRIFT: {len(drift)} resource(s) changed outside IaC")
    if not drift:
        print("None detected.\n" if md else "  none")
    for d in drift:
        act = label(d["change"]["actions"])
        gone = act == "delete"
        print(f"### `{d['address']}` ({'deleted outside IaC' if gone else act})\n" if md else f"  {d['address']}  [{'deleted outside IaC' if gone else act}]")
        if gone:
            continue
        rows = diff_attrs(d["change"])
        if md and rows:
            print("| Attribute | In state | Real |\n|---|---|---|")
        for path, b, a in rows:
            print(f"| `{path}` | `{b}` | `{a}` |" if md else f"      {path}: {b} -> {a}")
        if md:
            print()

    counts: dict[str, list[str]] = {}
    for c in changes:
        counts.setdefault(label(c["change"]["actions"]), []).append(c["address"])
    total = sum(len(v) for v in counts.values())
    print("## Planned changes\n" if md else f"\nPLANNED CHANGES: {total}")
    if not counts:
        print("None.\n" if md else "  none")
    for act in ("replace", "delete", "update", "create"):
        for addr in counts.pop(act, []):
            print(f"- **{act}** `{addr}`" if md else f"  {act:8} {addr}")
    for act, addrs in counts.items():
        for addr in addrs:
            print(f"- **{act}** `{addr}`" if md else f"  {act:8} {addr}")
    if any(label(c["change"]["actions"]) in ("replace", "delete") for c in changes):
        print("\n> Plan destroys or replaces resources. Review before any apply." if md else "\nWARNING: plan destroys or replaces resources. Review before any apply.")
    return 2 if drift or changes else 0


if __name__ == "__main__":
    sys.exit(main())
