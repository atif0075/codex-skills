#!/usr/bin/env python3
"""Replay a saved webhook payload to a local endpoint with a valid signature.

Usage:
  python3 replay_webhook.py --scheme stripe   --secret whsec_xxx  payload.json http://localhost:3000/webhooks/stripe
  python3 replay_webhook.py --scheme github   --secret s3cret     payload.json http://localhost:3000/webhooks/github --header X-GitHub-Event=push
  python3 replay_webhook.py --scheme standard --secret whsec_BASE64 payload.json http://localhost:8000/hooks
  python3 replay_webhook.py --scheme hmac --sig-header X-Signature --secret k payload.json URL
  add --dry-run to print the request instead of sending it.

The payload file is sent byte for byte, so signatures match what the receiver hashes.
Schemes: stripe (Stripe-Signature t=,v1=), github (X-Hub-Signature-256 sha256=),
standard (Standard Webhooks: webhook-id, webhook-timestamp, webhook-signature v1,),
hmac (hex HMAC-SHA256 of the body in a header you name), none.
Only the standard library is used. Exit code 0 on a 2xx response, 1 otherwise.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def sign(scheme: str, secret: str, body: bytes, sig_header: str) -> dict[str, str]:
    ts = str(int(time.time()))
    if scheme == "none":
        return {}
    if scheme == "stripe":
        mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
        return {"Stripe-Signature": f"t={ts},v1={mac}"}
    if scheme == "github":
        mac = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return {"X-Hub-Signature-256": f"sha256={mac}", "X-GitHub-Delivery": str(uuid.uuid4())}
    if scheme == "standard":
        key = base64.b64decode(secret.removeprefix("whsec_"))
        msg_id = f"msg_{uuid.uuid4().hex}"
        mac = hmac.new(key, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
        return {
            "webhook-id": msg_id,
            "webhook-timestamp": ts,
            "webhook-signature": "v1," + base64.b64encode(mac).decode(),
        }
    if scheme == "hmac":
        mac = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return {sig_header: mac}
    raise SystemExit(f"unknown scheme {scheme}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("payload", type=Path)
    p.add_argument("url")
    p.add_argument("--scheme", choices=["stripe", "github", "standard", "hmac", "none"], default="none")
    p.add_argument("--secret", default="", help="signing secret (use a test secret, never production)")
    p.add_argument("--sig-header", default="X-Signature", help="header name for --scheme hmac")
    p.add_argument("--header", action="append", default=[], help="extra header Name=Value (repeatable)")
    p.add_argument("--content-type", default="application/json")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    if a.scheme != "none" and not a.secret:
        p.error("--secret is required for signed schemes")
    host = a.url.split("/")[2] if "://" in a.url else ""
    if not (host.startswith("localhost") or host.startswith("127.0.0.1") or host.startswith("[::1]")):
        print(f"warn: {host or a.url} is not a local address; make sure this endpoint is a test target")

    body = a.payload.read_bytes()
    headers = {"Content-Type": a.content_type, "User-Agent": "replay-webhook/1.0"}
    headers.update(sign(a.scheme, a.secret, body, a.sig_header))
    for h in a.header:
        name, _, value = h.partition("=")
        headers[name.strip()] = value.strip()

    if a.dry_run:
        print(f"POST {a.url}")
        for k, v in headers.items():
            print(f"{k}: {v}")
        print(f"\n<{len(body)} bytes from {a.payload}>")
        return 0

    req = urllib.request.Request(a.url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status, text = resp.status, resp.read(2000).decode(errors="replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read(2000).decode(errors="replace")
    except urllib.error.URLError as e:
        print(f"error: could not reach {a.url}: {e.reason}")
        return 1
    print(f"{status} from {a.url}")
    if text.strip():
        print(text.strip())
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
