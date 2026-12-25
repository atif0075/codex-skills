#!/usr/bin/env python3
"""Lint SPF and DMARC records for a sending domain.

Usage:
  python3 check_email_dns.py --domain example.com            # looks records up with dig (needs network)
  python3 check_email_dns.py --spf "v=spf1 include:amazonses.com -all" \
                             --dmarc "v=DMARC1; p=none; rua=mailto:dmarc@example.com"

Checks: exactly one SPF record, top-level DNS-lookup count (limit 10, includes are not
expanded), a terminating all, no +all or ptr; DMARC syntax, policy, reporting address,
pct and alignment tags. Prints findings and exits 1 if any ERROR is found.
Standard library only; --domain shells out to `dig`.
"""
import argparse
import shutil
import subprocess
import sys

LOOKUP_MECHS = ("include:", "exists:", "redirect=", "ptr")


def dig_txt(name: str) -> list[str]:
    if not shutil.which("dig"):
        sys.exit("dig not found; pass --spf/--dmarc record text instead")
    try:
        out = subprocess.run(["dig", "+short", "+time=3", "+tries=1", "TXT", name],
                             capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        sys.exit(f"DNS lookup for {name} timed out (network off?); pass --spf/--dmarc record text instead")
    if out.returncode != 0:
        sys.exit(f"dig failed for {name} (network off?): {(out.stderr or out.stdout).strip()}")
    records = []
    for line in out.stdout.splitlines():
        # dig prints long TXT records as several quoted strings; join them.
        parts = [p for p in line.split('"') if p.strip()]
        records.append("".join(parts).strip())
    return [r for r in records if r]


def check_spf(records: list[str], findings: list[tuple[str, str]]) -> None:
    spf = [r for r in records if r.lower().startswith("v=spf1")]
    if not spf:
        findings.append(("ERROR", "no SPF record (v=spf1) found"))
        return
    if len(spf) > 1:
        findings.append(("ERROR", f"{len(spf)} SPF records found; receivers treat this as permerror"))
    terms = spf[0].split()[1:]
    lookups = 0
    for t in terms:
        bare = t.lstrip("+-~?").lower()
        if bare.startswith(LOOKUP_MECHS) or bare in ("a", "mx") or bare.startswith(("a:", "a/", "mx:", "mx/")):
            lookups += 1
        if bare.startswith("ptr"):
            findings.append(("WARN", "ptr mechanism is deprecated and slow (RFC 7208)"))
    if lookups > 10:
        findings.append(("ERROR", f"{lookups} DNS-lookup terms at top level (limit 10)"))
    else:
        findings.append(("INFO", f"{lookups} top-level DNS-lookup terms (includes may add more; limit 10)"))
    last = terms[-1].lower() if terms else ""
    if "+all" in [t.lower() for t in terms] or last == "all":
        findings.append(("ERROR", "+all lets anyone send as this domain"))
    elif not (last.endswith("all") or last.startswith("redirect=")):
        findings.append(("WARN", "record does not end with -all or ~all"))
    elif last == "?all":
        findings.append(("WARN", "?all is neutral and gives no protection"))
    if len(spf[0]) > 450:
        findings.append(("WARN", "SPF record is long; DNS responses over 512 bytes may fall back to TCP"))


def check_dmarc(records: list[str], findings: list[tuple[str, str]]) -> None:
    dm = [r for r in records if r.lower().startswith("v=dmarc1")]
    if not dm:
        findings.append(("ERROR", "no DMARC record at _dmarc.<domain>"))
        return
    if len(dm) > 1:
        findings.append(("ERROR", "multiple DMARC records; receivers ignore all of them"))
    tags = {}
    for part in dm[0].split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k.strip().lower()] = v.strip()
    p = tags.get("p", "").lower()
    if p not in ("none", "quarantine", "reject"):
        findings.append(("ERROR", f"missing or invalid p= tag ({p or 'absent'})"))
    elif p == "none":
        findings.append(("WARN", "p=none monitors only; move to quarantine then reject once reports are clean"))
    else:
        findings.append(("INFO", f"policy p={p}"))
    if "rua" not in tags:
        findings.append(("WARN", "no rua= aggregate report address; you will not see failures"))
    pct = tags.get("pct")
    if pct and pct != "100":
        findings.append(("INFO", f"pct={pct}: policy applies to a sample only"))
    for k in ("adkim", "aspf"):
        if tags.get(k, "r").lower() == "s":
            findings.append(("INFO", f"{k}=s strict alignment: subdomain senders will fail"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--domain")
    ap.add_argument("--spf", help="SPF record text")
    ap.add_argument("--dmarc", help="DMARC record text")
    a = ap.parse_args()
    if not (a.domain or a.spf or a.dmarc):
        ap.error("give --domain or at least one of --spf/--dmarc")

    findings: list[tuple[str, str]] = []
    spf_records = [a.spf] if a.spf else (dig_txt(a.domain) if a.domain else None)
    dmarc_records = [a.dmarc] if a.dmarc else (dig_txt(f"_dmarc.{a.domain}") if a.domain else None)
    if spf_records is not None:
        check_spf(spf_records, findings)
    if dmarc_records is not None:
        check_dmarc(dmarc_records, findings)

    for level, msg in findings:
        print(f"{level:5} {msg}")
    errors = sum(1 for lvl, _ in findings if lvl == "ERROR")
    print(f"\n{errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
