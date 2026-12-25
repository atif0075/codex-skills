#!/usr/bin/env python3
"""Decode a JWT WITHOUT verifying it and flag risky header and claim choices.

Usage:
  python3 jwt_audit.py <token>            # or '-' to read the token from stdin
  python3 jwt_audit.py <token> --max-lifetime 900 --expect-iss https://id.example.com --expect-aud api

Exit codes: 0 = no errors (warnings allowed), 1 = at least one error finding, 2 = not a JWT.
This never proves a token is valid: signature verification must happen in the server code.
"""
import argparse
import base64
import json
import sys
import time

ASYMMETRIC = {"RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA", "Ed25519"}
SYMMETRIC = {"HS256", "HS384", "HS512"}
SENSITIVE_HINTS = ("password", "passwd", "secret", "ssn", "card", "cvv", "token", "api_key", "apikey")


def b64url_json(part: str, label: str):
    try:
        padded = part + "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(padded.encode()))
    except Exception as exc:  # noqa: BLE001 - report any decode failure the same way
        raise ValueError(f"{label} is not base64url-encoded JSON ({exc})") from exc


def audit(header: dict, claims: dict, args) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    now = int(time.time())
    alg = header.get("alg")
    if alg is None or str(alg).lower() == "none":
        out.append(("error", "alg is 'none' or missing: verifiers must reject this token"))
    elif alg in SYMMETRIC:
        out.append(("warn", f"alg {alg} is a shared secret: every verifier can also mint tokens; prefer ES256/EdDSA when several services verify"))
    elif alg not in ASYMMETRIC:
        out.append(("warn", f"unrecognised alg {alg}"))
    if alg in ASYMMETRIC and "kid" not in header:
        out.append(("warn", "no kid header: key rotation will require a flag day"))
    for risky in ("jku", "x5u", "jwk"):
        if risky in header:
            out.append(("error", f"header carries '{risky}': never fetch or trust keys named by the token itself"))
    if "crit" in header:
        out.append(("warn", f"crit header present {header['crit']}: verifier must understand every listed extension"))

    exp, iat, nbf = claims.get("exp"), claims.get("iat"), claims.get("nbf")
    if exp is None:
        out.append(("error", "no exp claim: token never expires"))
    elif not isinstance(exp, (int, float)):
        out.append(("error", "exp is not a NumericDate (seconds since epoch)"))
    else:
        if exp > 10**11:
            out.append(("error", "exp looks like milliseconds, not seconds"))
        if exp < now:
            out.append(("info", f"token expired {now - int(exp)} s ago"))
        if isinstance(iat, (int, float)):
            life = int(exp - iat)
            level = "warn" if life > args.max_lifetime else "info"
            out.append((level, f"lifetime {life} s (threshold {args.max_lifetime} s)"))
    if iat is None:
        out.append(("warn", "no iat claim: cannot reason about token age or revoke-before timestamps"))
    elif isinstance(iat, (int, float)) and iat > now + 60:
        out.append(("warn", "iat is in the future: clock skew or forged token"))
    if isinstance(nbf, (int, float)) and nbf > now + 60:
        out.append(("info", "nbf is in the future: token not yet valid"))
    for claim in ("iss", "aud", "sub"):
        if claim not in claims:
            out.append(("warn", f"no {claim} claim"))
    if "jti" not in claims:
        out.append(("info", "no jti: individual tokens cannot be put on a denylist"))
    if args.expect_iss and claims.get("iss") != args.expect_iss:
        out.append(("error", f"iss {claims.get('iss')!r} != expected {args.expect_iss!r}"))
    if args.expect_aud:
        aud = claims.get("aud")
        auds = aud if isinstance(aud, list) else [aud]
        if args.expect_aud not in auds:
            out.append(("error", f"aud {aud!r} does not include {args.expect_aud!r}"))
    for key in claims:
        if any(h in key.lower() for h in SENSITIVE_HINTS):
            out.append(("warn", f"claim '{key}' looks sensitive: JWT payloads are readable by anyone holding the token"))
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("token", help="JWT string, or '-' for stdin")
    p.add_argument("--max-lifetime", type=int, default=900, help="warn when exp - iat exceeds this many seconds (default 900)")
    p.add_argument("--expect-iss")
    p.add_argument("--expect-aud")
    args = p.parse_args()
    token = sys.stdin.read().strip() if args.token == "-" else args.token.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    parts = token.split(".")
    if len(parts) == 5:
        print("This is a JWE (encrypted token); payload cannot be inspected without the key.")
        return 2
    if len(parts) != 3:
        print(f"Not a JWS compact token: expected 3 dot-separated parts, got {len(parts)}")
        return 2
    try:
        header = b64url_json(parts[0], "header")
        claims = b64url_json(parts[1], "payload")
    except ValueError as exc:
        print(exc)
        return 2
    print("header:", json.dumps(header, indent=2, sort_keys=True))
    print("claims:", json.dumps(claims, indent=2, sort_keys=True))
    print("signature present:", bool(parts[2]), "(NOT verified)")
    findings = audit(header, claims, args)
    print()
    for level, msg in findings:
        print(f"[{level}] {msg}")
    errors = sum(1 for lvl, _ in findings if lvl == "error")
    warns = sum(1 for lvl, _ in findings if lvl == "warn")
    print(f"\n{errors} error(s), {warns} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
