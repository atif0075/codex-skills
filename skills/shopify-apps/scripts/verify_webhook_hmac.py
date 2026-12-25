#!/usr/bin/env python3
"""Verify a captured Shopify webhook delivery against its X-Shopify-Hmac-Sha256 header.

Usage:
    python3 verify_webhook_hmac.py <raw-body-file> <hmac-header-value> <SECRET_ENV_VAR>

The secret is read from the named environment variable so it never appears in shell history.
The body file must contain the exact bytes Shopify sent (not re-serialised JSON).
Exit code 0 when the signature verifies, 1 when it does not, 2 on usage errors.
"""
import base64
import hashlib
import hmac
import json
import os
import sys


def digest(secret: str, body: bytes) -> str:
    return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__.strip())
        return 2
    path, header, env_name = sys.argv[1:]
    secret = os.environ.get(env_name)
    if not secret:
        print(f"error: environment variable {env_name} is empty or unset")
        return 2
    try:
        body = open(path, "rb").read()
    except OSError as exc:
        print(f"error: cannot read {path}: {exc}")
        return 2

    expected = digest(secret, body)
    if hmac.compare_digest(expected, header.strip()):
        print(f"OK: signature verifies for {len(body)} bytes")
        return 0

    print("FAIL: signature does not match")
    print(f"  body bytes: {len(body)}")
    hints = []
    if body.endswith(b"\n"):
        trimmed = body.rstrip(b"\r\n")
        if hmac.compare_digest(digest(secret, trimmed), header.strip()):
            hints.append("matches once the trailing newline is removed: the capture added a newline")
    try:
        reserialised = json.dumps(json.loads(body), separators=(",", ":")).encode()
        if reserialised != body:
            hints.append("make sure this file is the raw request body; a framework that parsed and "
                         "re-serialised the JSON changes whitespace and key order and breaks the HMAC")
    except ValueError:
        hints.append("body is not valid JSON: the capture may be truncated or decoded")
    if b"\r\n" in body:
        hints.append("body contains CRLF line endings: it was likely altered by a tool or editor")
    hints.append("check you are using the app's client secret (API secret key), not an access token")
    hints.append("if the app's secret was rotated recently, try the previous secret")
    for h in hints:
        print(f"  hint: {h}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
