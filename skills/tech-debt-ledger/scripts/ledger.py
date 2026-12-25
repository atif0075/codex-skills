#!/usr/bin/env python3
"""ledger.py - validate a tech-debt ledger CSV and turn it into a ranked,
capacity-fitted roadmap using CD3 (cost of delay divided by duration).

Stdlib only. Read-only on the ledger; writes only the outputs you name.

Ledger columns (header row required; see templates/debt-item.md):
  id, title, area, owner, evidence,
  interest_low_h, interest_high_h   hours/month lost while the debt stays (estimate range)
  risk_h                            expected hours/month of incident/rework risk
                                    (probability x impact, estimate), may be 0
  effort_low_d, effort_high_d       engineer-days to pay down (estimate range)
  deadline                          optional ISO date when cost jumps (EOL, contract)
  status                            open | planned | in-progress | done | wont-fix

Cost of delay per month (CoD) = midpoint(interest) + risk_h, in hours.
CD3 = CoD / midpoint(effort). Items with a deadline inside --horizon-days get
pulled forward. Payback months = effort hours / CoD.

Usage:
  ledger.py ledger.csv                       # validate + ranked table
  ledger.py ledger.csv --capacity 40 --quarters 4 --start 2027-01-01
  ledger.py ledger.csv --json roadmap.json --md roadmap.md
Exit codes: 0 ok, 1 validation errors, 2 bad input.
"""
import argparse
import csv
import datetime as dt
import json
import sys

REQUIRED = ["id", "title", "area", "owner", "evidence", "interest_low_h", "interest_high_h",
            "risk_h", "effort_low_d", "effort_high_d", "status"]
STATUSES = {"open", "planned", "in-progress", "done", "wont-fix"}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ledger")
    p.add_argument("--capacity", type=float, default=0, help="engineer-days per quarter for debt work")
    p.add_argument("--quarters", type=int, default=4)
    p.add_argument("--start", default=None, help="roadmap start date YYYY-MM-DD (default today)")
    p.add_argument("--hours-per-day", type=float, default=6.0, help="focused hours per engineer-day")
    p.add_argument("--horizon-days", type=int, default=180, help="deadline look-ahead for pull-forward")
    p.add_argument("--json", dest="json_out")
    p.add_argument("--md", dest="md_out")
    return p.parse_args()


def num(row, key, errors, rid):
    try:
        v = float(row.get(key, "") or 0)
        if v < 0:
            raise ValueError
        return v
    except ValueError:
        errors.append(f"{rid}: {key} must be a non-negative number, got {row.get(key)!r}")
        return 0.0


def main():
    a = parse_args()
    try:
        with open(a.ledger, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                print(f"error: ledger missing columns: {', '.join(missing)}", file=sys.stderr)
                return 2
            raw = list(reader)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    start = dt.date.fromisoformat(a.start) if a.start else dt.date.today()
    errors, items, seen = [], [], set()
    for row in raw:
        rid = (row.get("id") or "").strip() or "?"
        if rid in seen:
            errors.append(f"{rid}: duplicate id")
        seen.add(rid)
        for k in ("title", "area", "owner", "evidence"):
            if not (row.get(k) or "").strip():
                errors.append(f"{rid}: {k} is empty")
        status = (row.get("status") or "").strip()
        if status not in STATUSES:
            errors.append(f"{rid}: status {status!r} not in {sorted(STATUSES)}")
        il, ih = num(row, "interest_low_h", errors, rid), num(row, "interest_high_h", errors, rid)
        el, eh = num(row, "effort_low_d", errors, rid), num(row, "effort_high_d", errors, rid)
        risk = num(row, "risk_h", errors, rid)
        if ih < il:
            errors.append(f"{rid}: interest_high_h < interest_low_h")
        if eh < el or eh == 0:
            errors.append(f"{rid}: effort range invalid (high must be >= low and > 0)")
        deadline = None
        if (row.get("deadline") or "").strip():
            try:
                deadline = dt.date.fromisoformat(row["deadline"].strip())
            except ValueError:
                errors.append(f"{rid}: deadline not ISO date")
        if status in ("done", "wont-fix"):
            continue
        cod = (il + ih) / 2 + risk
        effort = (el + eh) / 2
        items.append({
            "id": rid, "title": row["title"].strip(), "area": row["area"].strip(), "owner": row["owner"].strip(),
            "status": status, "cod_h_per_month": round(cod, 1), "cod_range": f"{il + risk:g}-{ih + risk:g}",
            "effort_d": round(effort, 1), "effort_range": f"{el:g}-{eh:g}",
            "cd3": round(cod / effort, 2) if effort else 0.0,
            "payback_months": round(effort * a.hours_per_day / cod, 1) if cod else None,
            "deadline": deadline.isoformat() if deadline else "",
            "urgent": bool(deadline and (deadline - start).days <= a.horizon_days),
        })
    if errors:
        print("Validation errors:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    items.sort(key=lambda i: (not i["urgent"], -i["cd3"]))

    if a.capacity > 0:
        q, used = 0, 0.0
        for it in items:
            if q >= a.quarters:
                it["quarter"] = "backlog"
                continue
            if used + it["effort_d"] > a.capacity and used > 0:
                q, used = q + 1, 0.0
            if q >= a.quarters:
                it["quarter"] = "backlog"
                continue
            qs = start + dt.timedelta(days=91 * q)
            it["quarter"] = f"Q{q + 1} (from {qs.isoformat()})"
            used += it["effort_d"]
    total_cod = sum(i["cod_h_per_month"] for i in items)
    lines = [f"# Debt roadmap (ranked by CD3; all hours and days are estimates)\n",
             f"- Open items: {len(items)}; summed cost of delay: ~{round(total_cod)} h/month (estimate; midpoints)",
             f"- Ranking: deadline within {a.horizon_days} days first, then CD3 = CoD / effort\n",
             "| rank | id | title | area | owner | CoD h/mo (range) | effort d (range) | CD3 | payback mo | deadline | slot |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, it in enumerate(items, 1):
        lines.append(f"| {n} | {it['id']} | {it['title']} | {it['area']} | {it['owner']} | "
                     f"{it['cod_h_per_month']} ({it['cod_range']}) | {it['effort_d']} ({it['effort_range']}) | "
                     f"{it['cd3']} | {it['payback_months'] if it['payback_months'] is not None else '-'} | "
                     f"{it['deadline'] or '-'}{' !' if it['urgent'] else ''} | {it.get('quarter', '-')} |")
    out = "\n".join(lines) + "\n"
    print(out)
    if a.md_out:
        with open(a.md_out, "w", encoding="utf-8") as fh:
            fh.write(out)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as fh:
            json.dump({"start": start.isoformat(), "capacity_days_per_quarter": a.capacity, "items": items}, fh, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
