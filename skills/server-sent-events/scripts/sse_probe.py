#!/usr/bin/env python3
"""Probe a Server-Sent Events endpoint and report what a browser EventSource would see.

Checks status, Content-Type, caching and compression headers, then parses events
per the HTML spec (event/data/id/retry fields, comment lines, blank-line dispatch)
and measures time to headers, time to first event and the gaps between events.
Large gaps followed by bursts usually mean a proxy or compression layer is buffering.

Usage:
  python3 sse_probe.py URL [--events N] [--timeout SECONDS]
                           [--header 'Name: value'] [--last-event-id ID]

Exit codes: 0 ok, 1 protocol or header problem, 2 connection error or timeout.
Standard library only (Python 3.10+).
"""
from __future__ import annotations

import argparse
import socket
import sys
import time
import urllib.error
import urllib.request


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Probe an SSE endpoint.")
    p.add_argument("url")
    p.add_argument("--events", type=int, default=5, help="stop after N events (default 5)")
    p.add_argument("--timeout", type=float, default=30.0,
                   help="seconds to wait for each read (default 30)")
    p.add_argument("--header", action="append", default=[],
                   help="extra request header, repeatable: 'Authorization: Bearer x'")
    p.add_argument("--last-event-id", help="send Last-Event-ID to test resume")
    return p.parse_args()


def main() -> int:
    a = parse_args()
    headers = {"Accept": "text/event-stream", "Cache-Control": "no-cache"}
    for h in a.header:
        name, _, value = h.partition(":")
        if not value:
            print(f"bad --header {h!r}, expected 'Name: value'", file=sys.stderr)
            return 2
        headers[name.strip()] = value.strip()
    if a.last_event_id is not None:
        headers["Last-Event-ID"] = a.last_event_id

    req = urllib.request.Request(a.url, headers=headers)
    problems: list[str] = []
    t0 = time.monotonic()
    try:
        resp = urllib.request.urlopen(req, timeout=a.timeout)
    except urllib.error.HTTPError as e:
        note = " (204 tells EventSource to stop reconnecting)" if e.code == 204 else ""
        print(f"FAIL status {e.code}{note}; EventSource only accepts 200")
        return 1
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        print(f"FAIL connection: {e}")
        return 2

    t_headers = time.monotonic() - t0
    print(f"status        {resp.status}")
    print(f"headers in    {t_headers * 1000:.0f} ms")
    ctype = resp.headers.get("Content-Type", "")
    print(f"content-type  {ctype or '(missing)'}")
    if resp.status != 200:
        problems.append(f"status {resp.status}, expected 200")
    if not ctype.lower().startswith("text/event-stream"):
        print("FAIL Content-Type is not text/event-stream; EventSource fails the connection "
              "and does not reconnect")
        resp.close()
        return 1
    cache = resp.headers.get("Cache-Control", "")
    print(f"cache-control {cache or '(missing)'}")
    if "no-cache" not in cache and "no-store" not in cache:
        problems.append("Cache-Control lacks no-cache; intermediaries may buffer or cache the stream")
    enc = resp.headers.get("Content-Encoding")
    if enc:
        problems.append(f"Content-Encoding {enc}: compression often buffers events unless flushed per event")
    for name in ("Transfer-Encoding", "X-Accel-Buffering", "Connection"):
        if resp.headers.get(name):
            print(f"{name.lower():<13} {resp.headers.get(name)}")

    events: list[dict] = []
    cur: dict = {"event": "message", "data": [], "id": None}
    last_t = time.monotonic()
    comments = 0
    timed_out = False
    try:
        while len(events) < a.events:
            raw = resp.readline()
            if not raw:
                problems.append("server closed the stream; EventSource will reconnect after retry delay")
                break
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line == "":
                if cur["data"]:
                    now = time.monotonic()
                    cur["gap_ms"] = (now - last_t) * 1000
                    cur["at_ms"] = (now - t0) * 1000
                    last_t = now
                    events.append(cur)
                    data = "\n".join(cur["data"])
                    shown = data if len(data) <= 80 else data[:77] + "..."
                    print(f"event #{len(events):<3} +{cur['gap_ms']:7.0f} ms  "
                          f"type={cur['event']} id={cur['id']} data={shown!r}")
                cur = {"event": "message", "data": [], "id": cur["id"]}
                continue
            if line.startswith(":"):
                comments += 1
                continue
            field, sep, value = line.partition(":")
            if sep and value.startswith(" "):
                value = value[1:]
            if field == "data":
                cur["data"].append(value)
            elif field == "event":
                cur["event"] = value or "message"
            elif field == "id":
                if "\0" not in value:
                    cur["id"] = value
            elif field == "retry":
                print(f"retry         {value} ms" if value.isdigit() else f"retry ignored: {value!r}")
            else:
                msg = f"unknown field {field!r} (ignored by browsers)"
                if msg not in problems:
                    problems.append(msg)
    except (socket.timeout, TimeoutError):
        timed_out = True
        problems.append(f"no data for {a.timeout:.0f} s; add a ':' heartbeat comment every 15-30 s "
                        "or check proxy buffering")
    finally:
        resp.close()

    print(f"comments      {comments} heartbeat/comment lines")
    if events:
        print(f"first event   {events[0]['at_ms']:.0f} ms after request")
        gaps = [e["gap_ms"] for e in events[1:]]
        if len(gaps) >= 3:
            fast = sum(1 for g in gaps if g < 5)
            if fast >= len(gaps) - 1 and events[0]["at_ms"] > 2000:
                problems.append("events arrived in one burst after a long wait: likely buffering "
                                "(proxy_buffering, compression, or missing flush)")
    else:
        problems.append("no events received")

    if problems:
        print("\nPROBLEMS")
        for p in problems:
            print(f"- {p}")
        return 2 if timed_out and not events else 1
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
