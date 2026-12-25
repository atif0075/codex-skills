#!/usr/bin/env python3
"""Check that a new Solidity storage layout is upgrade-compatible with an old one.

Usage:
    forge inspect src/VaultV1.sol:VaultV1 storageLayout --json > old.json
    forge inspect src/VaultV2.sol:VaultV2 storageLayout --json > new.json
    python3 storage_layout_diff.py old.json new.json

Accepts solc storageLayout JSON ({"storage": [...], "types": {...}}) as printed
by forge inspect or found in solc/Hardhat build-info output.

Rules checked for linear (non-namespaced) storage:
  ERROR  an old variable was removed, or its name now sits at another slot/offset
  ERROR  an old variable changed type or byte size at its position
  ERROR  a new variable was inserted inside the old layout (outside a shrunk __gap)
  ERROR  a __gap shrank by a different number of slots than the variables placed in it
  WARN   an old variable was renamed (same slot, offset and type)
  OK     new variables appended after the old layout, or placed into a shrunk __gap

ERC-7201 namespaced storage does not appear in this output; validate it with
OpenZeppelin's upgrade tooling instead.

Exit codes: 0 compatible, 1 incompatible, 2 usage or parse error.
"""
from __future__ import annotations

import json
import re
import sys

ARRAY_LEN = re.compile(r"\[(\d+)\]$")


def load(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        sys.exit(2)
    if "storageLayout" in data:
        data = data["storageLayout"]
    if "storage" not in data or "types" not in data:
        print(f"error: {path} is not a storageLayout JSON", file=sys.stderr)
        sys.exit(2)
    types = data["types"] or {}
    entries = []
    for s in data["storage"]:
        t = types.get(s["type"], {})
        entries.append({
            "label": s["label"],
            "slot": int(s["slot"]),
            "offset": int(s["offset"]),
            "type": t.get("label", s["type"]),
            "bytes": int(t.get("numberOfBytes", "0")),
        })
    return entries


def slots_used(e) -> int:
    return max(1, (e["offset"] + e["bytes"] + 31) // 32)


def is_gap(e) -> bool:
    return e["label"].startswith("__gap") and bool(ARRAY_LEN.search(e["type"]))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    old, new = load(sys.argv[1]), load(sys.argv[2])
    errors, warns = [], []
    new_at = {(e["slot"], e["offset"]): e for e in new}
    new_by_label = {e["label"]: e for e in new}
    gap_regions = []  # slot ranges freed by a shrunk gap

    for o in old:
        n = new_at.get((o["slot"], o["offset"]))
        where = f"slot {o['slot']} offset {o['offset']}"
        if is_gap(o):
            old_end = o["slot"] + slots_used(o)
            new_gap = next((e for e in new if is_gap(e) and e["slot"] + slots_used(e) == old_end), None)
            if new_gap is None:
                errors.append(f"{o['label']} ({where}): gap removed or its end moved; layout after it shifts")
                continue
            freed = (o["slot"], new_gap["slot"])
            used = sum(slots_used(e) for e in new if freed[0] <= e["slot"] < freed[1])
            if used != freed[1] - freed[0]:
                errors.append(f"{o['label']}: shrank by {freed[1] - freed[0]} slots but new variables use {used}")
            gap_regions.append(freed)
            continue
        moved = new_by_label.get(o["label"])
        if moved is not None and (moved["slot"], moved["offset"]) != (o["slot"], o["offset"]):
            errors.append(f"'{o['label']}' moved from {where} to slot {moved['slot']} "
                          f"offset {moved['offset']} (something was inserted or reordered before it)")
            continue
        if n is None:
            errors.append(f"'{o['label']}' ({o['type']}) at {where} was removed")
            continue
        if n["type"] != o["type"] or n["bytes"] != o["bytes"]:
            errors.append(f"'{o['label']}' at {where} changed type {o['type']} -> {n['type']}")
        elif n["label"] != o["label"]:
            warns.append(f"'{o['label']}' at {where} renamed to '{n['label']}' (safe, check intent)")

    old_keys = {(e["slot"], e["offset"]) for e in old}
    old_end = max((e["slot"] + slots_used(e) for e in old), default=0)
    for n in new:
        if (n["slot"], n["offset"]) in old_keys or is_gap(n):
            continue
        if any(a <= n["slot"] < b for a, b in gap_regions):
            continue
        if n["slot"] < old_end:
            errors.append(f"'{n['label']}' inserted at slot {n['slot']} inside the old layout")

    added = [n["label"] for n in new if n["slot"] >= old_end and not is_gap(n)]
    for w in warns:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"\nold vars: {len(old)}, new vars: {len(new)}, appended: {', '.join(added) or 'none'}")
    print("result: " + ("INCOMPATIBLE" if errors else "compatible"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
