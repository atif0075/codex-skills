#!/usr/bin/env python3
"""Verify a captured Paddle Billing or Lemon Squeezy webhook signature offline.

Usage:
  python3 verify_webhook.py paddle --body payload.json --signature 'ts=1700000000;h1=abc...' [--max-age 300]
  python3 verify_webhook.py lemonsqueezy --body payload.json --signature 'abc123...'
  python3 verify_webhook.py --self-test

The signing secret is read from the WEBHOOK_SECRET environment variable so it never lands in
shell history. The body file must contain the exact bytes received (no reformatting).
Exit code 0 = valid, 1 = invalid, 2 = usage error.
"""
import argparse
import hashlib
import hmac
import os
import sys
import time


def _hex_hmac(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_paddle(body: bytes, header: str, secret: str, max_age: int | None, now: float | None = None):
    parts = {}
    for item in header.split(";"):
        if "=" in item:
            key, value = item.split("=", 1)
            parts.setdefault(key.strip(), []).append(value.strip())
    ts = (parts.get("ts") or [None])[0]
    candidates = parts.get("h1") or []
    if not ts or not candidates:
        return False, "header must contain ts=... and at least one h1=..."
    if max_age is not None:
        age = (now or time.time()) - int(ts)
        if abs(age) > max_age:
            return False, f"timestamp is {int(age)}s old (limit {max_age}s): possible replay"
    expected = _hex_hmac(secret, ts.encode() + b":" + body)
    if any(hmac.compare_digest(expected, c) for c in candidates):
        return True, "valid Paddle signature"
    return False, "no h1 value matches HMAC-SHA256(secret, ts + ':' + raw_body)"


def verify_lemonsqueezy(body: bytes, header: str, secret: str):
    expected = _hex_hmac(secret, body)
    if hmac.compare_digest(expected, header.strip()):
        return True, "valid Lemon Squeezy signature"
    return False, "X-Signature does not match HMAC-SHA256(secret, raw_body)"


def self_test() -> int:
    secret = "test_secret"
    body = b'{"event_type":"transaction.completed","data":{"id":"txn_01"}}'
    ts = "1700000000"
    good = f"ts={ts};h1={_hex_hmac(secret, ts.encode() + b':' + body)}"
    checks = [
        verify_paddle(body, good, secret, 300, now=1700000010)[0] is True,
        verify_paddle(body + b" ", good, secret, 300, now=1700000010)[0] is False,
        verify_paddle(body, good, secret, 300, now=1700009999)[0] is False,
        verify_lemonsqueezy(body, _hex_hmac(secret, body), secret)[0] is True,
        verify_lemonsqueezy(body, _hex_hmac("other", body), secret)[0] is False,
    ]
    print(f"self-test: {sum(checks)}/{len(checks)} checks passed")
    return 0 if all(checks) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("provider", nargs="?", choices=["paddle", "lemonsqueezy"])
    parser.add_argument("--body", help="file with the exact raw request body")
    parser.add_argument("--signature", help="Paddle-Signature or X-Signature header value")
    parser.add_argument("--max-age", type=int, default=None, help="Paddle only: reject older timestamps (seconds)")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return self_test()
    if not (args.provider and args.body and args.signature):
        parser.print_usage(sys.stderr)
        return 2
    secret = os.environ.get("WEBHOOK_SECRET")
    if not secret:
        print("error: set WEBHOOK_SECRET to the endpoint signing secret", file=sys.stderr)
        return 2
    with open(args.body, "rb") as fh:
        body = fh.read()
    if args.provider == "paddle":
        ok, msg = verify_paddle(body, args.signature, secret, args.max_age)
    else:
        ok, msg = verify_lemonsqueezy(body, args.signature, secret)
    print(("OK: " if ok else "FAIL: ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
