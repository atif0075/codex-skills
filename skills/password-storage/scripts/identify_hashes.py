#!/usr/bin/env python3
"""Classify stored password hashes by scheme and strength.

Usage: python3 identify_hashes.py <file>   (one hash per line; '-' reads stdin)

Prints a count per scheme with parameters, never the hashes themselves.
Exit code: 0 if every hash is a modern scheme at or above OWASP minimums,
1 if any weak, under-parameterised or unknown hash is present, 2 on usage error.
"""
import re
import sys
from collections import Counter

ARGON = re.compile(r"^\$(argon2id|argon2i|argon2d)\$(?:v=\d+\$)?m=(\d+),t=(\d+),p=(\d+)\$")
BCRYPT = re.compile(r"^\$2[abxy]?\$(\d{2})\$[./A-Za-z0-9]{53}$")
SCRYPT_PHC = re.compile(r"^\$scrypt\$ln=(\d+),r=(\d+),p=(\d+)\$")
DJANGO_PBKDF2 = re.compile(r"^pbkdf2_(sha256|sha1)\$(\d+)\$")
PASSLIB_PBKDF2 = re.compile(r"^\$pbkdf2(?:-(sha256|sha512))?\$(\d+)\$")
WERKZEUG = re.compile(r"^(pbkdf2|scrypt):([a-z0-9]+)(?::(\d+))?(?::(\d+):(\d+))?\$")
HEX = re.compile(r"^[0-9a-fA-F]+$")


def classify(h: str) -> tuple[str, bool]:
    """Return (label, ok)."""
    m = ARGON.match(h)
    if m:
        kind, mem, t, p = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        ok = kind == "argon2id" and ((mem >= 19456 and t >= 2) or (mem >= 47104 and t >= 1))
        return f"{kind} m={mem} t={t} p={p}", ok
    m = BCRYPT.match(h)
    if m:
        cost = int(m.group(1))
        return f"bcrypt cost={cost}", cost >= 10
    m = SCRYPT_PHC.match(h)
    if m:
        ln = int(m.group(1))
        return f"scrypt N=2^{ln} r={m.group(2)} p={m.group(3)}", ln >= 17
    m = DJANGO_PBKDF2.match(h)
    if m:
        algo, it = m.group(1), int(m.group(2))
        return f"django pbkdf2_{algo} iterations={it}", algo == "sha256" and it >= 600_000
    m = PASSLIB_PBKDF2.match(h)
    if m:
        algo, it = m.group(1) or "sha1", int(m.group(2))
        return f"passlib pbkdf2-{algo} iterations={it}", algo != "sha1" and it >= 600_000
    m = WERKZEUG.match(h)
    if m:
        kind = m.group(1)
        if kind == "pbkdf2":
            it = int(m.group(3) or 0)
            return f"werkzeug pbkdf2:{m.group(2)} iterations={it}", it >= 600_000
        return f"werkzeug scrypt n={m.group(2)}", int(m.group(2)) >= 2 ** 15
    if h.startswith("argon2$") or h.startswith("bcrypt_sha256$") or h.startswith("bcrypt$"):
        return "django " + h.split("$", 1)[0], True
    if h.startswith("$1$"):
        return "md5-crypt (weak)", False
    if h.startswith("$5$") or h.startswith("$6$"):
        return "sha-crypt (" + h[1] + ")", False
    if h.startswith("md5$") or h.startswith("sha1$") or h.startswith("unsalted_"):
        return "django legacy " + h.split("$", 1)[0] + " (weak)", False
    if HEX.match(h):
        names = {32: "md5 or ntlm", 40: "sha1", 64: "sha256", 128: "sha512"}
        return f"bare hex {names.get(len(h), str(len(h)) + ' chars')} (weak)", False
    return "unknown", False


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    src = sys.stdin if sys.argv[1] == "-" else open(sys.argv[1], encoding="utf-8", errors="replace")
    counts: Counter[str] = Counter()
    bad: Counter[str] = Counter()
    empty = 0
    with src:
        for line in src:
            h = line.strip()
            if not h:
                empty += 1
                continue
            label, ok = classify(h)
            counts[label] += 1
            if not ok:
                bad[label] += 1
    total = sum(counts.values())
    if total == 0:
        print("no hashes found")
        return 2
    width = max(len(k) for k in counts)
    for label, n in counts.most_common():
        flag = "NEEDS UPGRADE" if label in bad else "ok"
        print(f"{label:<{width}}  {n:>8}  {n / total:6.1%}  {flag}")
    if empty:
        print(f"(skipped {empty} empty rows: accounts without a password, e.g. SSO-only)")
    weak = sum(bad.values())
    print(f"\ntotal={total} needs_upgrade={weak}")
    return 1 if weak else 0


if __name__ == "__main__":
    sys.exit(main())
