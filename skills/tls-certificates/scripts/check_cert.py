#!/usr/bin/env python3
"""Check the TLS certificate a server presents: trust, hostname, SANs, expiry.

Usage:
    python3 scripts/check_cert.py example.com
    python3 scripts/check_cert.py example.com:8443 api.example.com --days 21
    python3 scripts/check_cert.py 10.0.0.5:443 --sni app.internal --cafile ca.pem

Exit codes: 0 all good, 1 at least one host failed or expires within --days,
2 usage error. Standard library only; needs network access to the hosts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import socket
import ssl
import sys


def parse_target(target: str) -> tuple[str, int]:
    if target.startswith("["):  # [::1]:443
        host, _, rest = target[1:].partition("]")
        return host, int(rest.lstrip(":") or 443)
    if target.count(":") == 1:
        host, port = target.split(":")
        return host, int(port)
    return target, 443


def name_of(rdns) -> str:
    short = {"commonName": "CN", "organizationName": "O"}
    parts = [f"{short[k]}={v}" for rdn in rdns for k, v in rdn if k in short]
    return ", ".join(parts) or "?"


SYSTEM_BUNDLES = (
    "/etc/ssl/certs/ca-certificates.crt",  # Debian, Ubuntu, Alpine
    "/etc/pki/tls/certs/ca-bundle.crt",  # RHEL, Fedora
    "/etc/ssl/cert.pem",  # macOS, BSD
)


def make_context(cafile: str | None) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=cafile)
    # Some Python builds (python.org on macOS) ship with an empty default store.
    if not ctx.get_ca_certs() and ctx.cert_store_stats()["x509_ca"] == 0:
        for bundle in SYSTEM_BUNDLES:
            try:
                ctx.load_verify_locations(cafile=bundle)
                break
            except OSError:
                continue
    return ctx


def check(target: str, sni: str | None, cafile: str | None, days: int, timeout: float) -> bool:
    host, port = parse_target(target)
    server_name = sni or host
    ctx = make_context(cafile)
    label = f"{host}:{port}" + (f" (SNI {server_name})" if server_name != host else "")
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=server_name) as tls:
                cert = tls.getpeercert()
                version = tls.version()
    except ssl.SSLCertVerificationError as exc:
        print(f"FAIL {label}: verification failed: {exc.verify_message} (code {exc.verify_code})")
        hints = {
            10: "certificate expired - renewal is not running or the server was not reloaded",
            18: "self-signed certificate - wrong cert served or missing --cafile",
            19: "self-signed CA in chain - private CA not trusted here",
            20: "unable to get local issuer - server likely omits the intermediate (serve fullchain)",
            62: "hostname mismatch - check SANs and SNI",
        }
        if exc.verify_code in hints:
            print(f"     hint: {hints[exc.verify_code]}")
        return False
    except (OSError, ssl.SSLError) as exc:
        print(f"FAIL {label}: {type(exc).__name__}: {exc}")
        return False

    not_after = dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(cert["notAfter"]), dt.timezone.utc)
    not_before = dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(cert["notBefore"]), dt.timezone.utc)
    left = (not_after - dt.datetime.now(dt.timezone.utc)).days
    sans = [v for k, v in cert.get("subjectAltName", ()) if k in ("DNS", "IP Address")]
    lifetime = (not_after - not_before).days
    ok = left >= days
    status = "OK  " if ok else "WARN"
    print(f"{status} {label}: {version}, expires {not_after:%Y-%m-%d} ({left} days left, {lifetime}-day cert)")
    print(f"     subject: {name_of(cert.get('subject', ()))}")
    print(f"     issuer:  {name_of(cert.get('issuer', ()))}")
    print(f"     SANs:    {', '.join(sans) if sans else '(none)'}")
    if not ok:
        print(f"     expires within the {days}-day threshold - check the renewal job and reload hook")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", help="host or host:port")
    ap.add_argument("--days", type=int, default=14, help="warn if fewer days remain (default 14)")
    ap.add_argument("--sni", help="server name to send instead of the host (for IPs or load balancers)")
    ap.add_argument("--cafile", help="extra CA bundle for private CAs")
    ap.add_argument("--timeout", type=float, default=8.0)
    args = ap.parse_args()
    results = [check(t, args.sni, args.cafile, args.days, args.timeout) for t in args.targets]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
