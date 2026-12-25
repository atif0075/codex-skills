#!/usr/bin/env python3
"""Report cost allocation tag coverage from a billing export CSV.

Works with FOCUS exports (a JSON "Tags" column) out of the box, and with exports
that store each tag in its own column via --tag-column key=ColumnName.

Usage:
  python3 tag_coverage.py export.csv --required owner,env,cost-center
  python3 tag_coverage.py cur.csv --cost-col line_item_unblended_cost \
      --group-col line_item_product_code \
      --tag-column owner=resource_tags_user_owner --tag-column env=resource_tags_user_env \
      --required owner,env --max-untagged 10

Exit codes: 0 ok, 1 untagged share above --max-untagged, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", help="billing export CSV (FOCUS or provider-specific)")
    p.add_argument("--required", required=True, help="comma-separated tag keys every cost should carry")
    p.add_argument("--cost-col", default="EffectiveCost", help="cost column (default EffectiveCost)")
    p.add_argument("--group-col", default="ServiceName", help="column to break untagged cost down by")
    p.add_argument("--tags-col", default="Tags", help="column holding a JSON object of tags (FOCUS)")
    p.add_argument("--tag-column", action="append", default=[], metavar="KEY=COLUMN",
                   help="map a tag key to its own column; repeatable")
    p.add_argument("--top", type=int, default=10, help="rows to show in the breakdown")
    p.add_argument("--max-untagged", type=float, default=None,
                   help="fail (exit 1) if untagged percentage of cost exceeds this")
    return p.parse_args()


def money(raw: str) -> Decimal:
    try:
        return Decimal(raw.strip() or "0")
    except InvalidOperation:
        return Decimal("0")


def main() -> int:
    a = parse_args()
    required = [k.strip().lower() for k in a.required.split(",") if k.strip()]
    mapped = {}
    for item in a.tag_column:
        if "=" not in item:
            print(f"error: --tag-column expects KEY=COLUMN, got {item!r}", file=sys.stderr)
            return 2
        k, col = item.split("=", 1)
        mapped[k.strip().lower()] = col.strip()

    total = Decimal("0")
    untagged = Decimal("0")
    missing_by_key: dict[str, Decimal] = defaultdict(Decimal)
    untagged_by_group: dict[str, Decimal] = defaultdict(Decimal)
    rows = 0

    try:
        fh = open(a.csv, newline="", encoding="utf-8-sig")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    with fh:
        reader = csv.DictReader(fh)
        cols = set(reader.fieldnames or [])
        if a.cost_col not in cols:
            print(f"error: cost column {a.cost_col!r} not found; columns: {sorted(cols)[:15]}...", file=sys.stderr)
            return 2
        use_json = not mapped
        if use_json and a.tags_col not in cols:
            print(f"error: tags column {a.tags_col!r} not found; use --tag-column KEY=COLUMN", file=sys.stderr)
            return 2
        for row in reader:
            rows += 1
            cost = money(row.get(a.cost_col, ""))
            total += cost
            if use_json:
                try:
                    tags = {str(k).lower(): str(v) for k, v in json.loads(row.get(a.tags_col) or "{}").items()}
                except (json.JSONDecodeError, AttributeError):
                    tags = {}
            else:
                tags = {k: (row.get(col) or "") for k, col in mapped.items()}
            missing = [k for k in required if not tags.get(k, "").strip()]
            for k in missing:
                missing_by_key[k] += cost
            if missing:
                untagged += cost
                untagged_by_group[row.get(a.group_col) or "(none)"] += cost

    if rows == 0:
        print("error: no data rows", file=sys.stderr)
        return 2

    pct = float(untagged / total * 100) if total else 0.0
    print(f"rows: {rows}")
    print(f"total cost: {total:.2f}")
    print(f"cost missing at least one required tag: {untagged:.2f} ({pct:.1f}%)")
    print("\nmissing cost by tag key:")
    for k in required:
        share = float(missing_by_key[k] / total * 100) if total else 0.0
        print(f"  {k:<20} {missing_by_key[k]:>14.2f}  {share:5.1f}%")
    print(f"\ntop untagged by {a.group_col}:")
    for name, cost in sorted(untagged_by_group.items(), key=lambda kv: kv[1], reverse=True)[: a.top]:
        print(f"  {name[:40]:<40} {cost:>14.2f}")

    if a.max_untagged is not None and pct > a.max_untagged:
        print(f"\nFAIL: untagged share {pct:.1f}% exceeds {a.max_untagged}%")
        return 1
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
