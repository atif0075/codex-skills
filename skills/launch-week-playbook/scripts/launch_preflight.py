#!/usr/bin/env python3
"""Launch preflight checks and tagged-link builder (stdlib only, read-only).

Subcommands
  check   For each URL: HTTP status, redirect target, median response time over N
          requests, <title>, meta description, canonical, Open Graph and Twitter card
          tags, and whether og:image itself loads. Exit 2 if any URL fails.
  links   Build UTM-tagged links per channel from a base URL into a CSV, so every
          launch post uses a consistent, attributable link.

Examples:
  launch_preflight.py check --url https://acme.dev --url https://acme.dev/pricing --url https://docs.acme.dev/start --runs 5
  launch_preflight.py check --file launch-urls.txt --max-ms 1500
  launch_preflight.py links --base https://acme.dev/ --campaign launch-2026-11 \
      --channel producthunt:launch --channel x:social --channel linkedin:social --channel newsletter:email \
      --out launch-links.csv
  launch_preflight.py links ... --dry-run     # print instead of writing

Exit codes: 0 ok, 1 bad args, 2 at least one URL failed a check.
"""
from __future__ import annotations

import argparse
import csv
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode, urljoin, urlparse, urlunparse, parse_qsl

UA = "Mozilla/5.0 (launch-preflight; +https://example.invalid)"


def get(url, method="GET", timeout=20):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Accept": "*/*"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(1_500_000) if method == "GET" else b""
            return r.status, r.geturl(), (time.perf_counter() - t0) * 1000, body.decode("utf-8", "replace"), r.headers
    except urllib.error.HTTPError as e:
        return e.code, url, (time.perf_counter() - t0) * 1000, "", (e.headers or {})
    except (urllib.error.URLError, TimeoutError) as e:
        return None, str(e), (time.perf_counter() - t0) * 1000, "", {}


def meta(html, attr, name):
    for m in re.finditer(r"<meta\b[^>]*>", html, re.I):
        tag = m.group(0)
        if re.search(rf'{attr}\s*=\s*["\']{re.escape(name)}["\']', tag, re.I):
            c = re.search(r'content\s*=\s*["\']([^"\']*)["\']', tag, re.I)
            return c.group(1).strip() if c else ""
    return None


def cmd_check(a):
    urls = list(a.url)
    if a.file:
        with open(a.file, encoding="utf-8") as fh:
            urls += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if not urls:
        print("give --url or --file", file=sys.stderr)
        return 1
    failed = 0
    print("# Launch preflight\n")
    print("| url | status | final url | median ms | title | description | canonical | og:title | og:image | twitter:card | issues |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for u in urls:
        times, issues = [], []
        status, final, ms, html, headers = get(u)
        times.append(ms)
        for _ in range(max(0, a.runs - 1)):
            times.append(get(u)[2])
        med = statistics.median(times)
        if status != 200:
            issues.append(f"status {status}")
        if final != u and status == 200 and urlparse(final).netloc != urlparse(u).netloc:
            issues.append("redirects to another host")
        if med > a.max_ms:
            issues.append(f"slow (> {a.max_ms} ms)")
        if "noindex" in (headers.get("X-Robots-Tag", "") + (meta(html, "name", "robots") or "")).lower():
            issues.append("noindex")
        title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        title = title.group(1).strip() if title else None
        desc = meta(html, "name", "description")
        canon = re.search(r'<link\b[^>]*rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', html, re.I)
        canon = canon.group(1) if canon else None
        ogt = meta(html, "property", "og:title")
        ogi = meta(html, "property", "og:image")
        tw = meta(html, "name", "twitter:card")
        for label, v in (("title", title), ("meta description", desc), ("og:title", ogt), ("og:image", ogi), ("twitter:card", tw)):
            if not v:
                issues.append(f"missing {label}")
        if ogi:
            img = urljoin(final if status == 200 else u, ogi)
            if not ogi.startswith("https://"):
                issues.append("og:image should be an absolute https URL")
            ist, _, _, _, ih = get(img, method="GET" if a.fetch_images else "HEAD")
            if ist != 200:
                issues.append(f"og:image HTTP {ist}")
            elif not ih.get("Content-Type", "").startswith("image/"):
                issues.append(f"og:image content-type {ih.get('Content-Type')}")
        if issues:
            failed += 1
        short = lambda s, n=30: (s[:n] + "...") if s and len(s) > n else (s or "-")
        print(f"| {u} | {status} | {short(final, 40)} | {med:.0f} | {short(title)} | {short(desc)} | {short(canon, 40)} | "
              f"{short(ogt)} | {short(ogi, 40)} | {tw or '-'} | {'; '.join(issues) or 'ok'} |")
    print(f"\n{len(urls) - failed}/{len(urls)} URLs passed. Also paste each URL into the X, LinkedIn and Slack "
          "previews (or their card validators) once, since each platform caches cards.")
    return 2 if failed else 0


def cmd_links(a):
    rows = []
    for ch in a.channel:
        if ":" not in ch:
            print(f"--channel must be source:medium, got {ch}", file=sys.stderr)
            return 1
        source, medium = ch.split(":", 1)
        p = urlparse(a.base)
        q = dict(parse_qsl(p.query))
        q.update({"utm_source": source, "utm_medium": medium, "utm_campaign": a.campaign})
        if a.content:
            q["utm_content"] = a.content
        rows.append({"channel": source, "medium": medium, "url": urlunparse(p._replace(query=urlencode(q)))})
    if a.dry_run or not a.out:
        for r in rows:
            print(f"{r['channel']:<14} {r['url']}")
        if a.dry_run:
            return 0
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["channel", "medium", "url"])
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {len(rows)} links to {a.out}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--url", action="append", default=[])
    c.add_argument("--file", default="", help="file with one URL per line")
    c.add_argument("--runs", type=int, default=3, help="requests per URL for the median (default 3)")
    c.add_argument("--max-ms", type=float, default=2000, help="flag median above this (default 2000)")
    c.add_argument("--fetch-images", action="store_true", help="GET og:image instead of HEAD (some CDNs reject HEAD)")
    l = sub.add_parser("links")
    l.add_argument("--base", required=True)
    l.add_argument("--campaign", required=True)
    l.add_argument("--channel", action="append", required=True, help="source:medium, repeatable")
    l.add_argument("--content", default="", help="optional utm_content")
    l.add_argument("--out", default="")
    l.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        return {"check": cmd_check, "links": cmd_links}[a.cmd](a)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
