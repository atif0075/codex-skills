#!/usr/bin/env python3
"""Offline helper for OpenAI Batch API files (standard library only).

  check  INPUT.jsonl
      Validate a batch input file before upload: JSON per line, unique custom_id,
      method POST, one supported endpoint, one model, no stream=true, size and
      line-count limits. Exits 1 on any error.

  merge  INPUT.jsonl OUTPUT.jsonl [ERRORS.jsonl] --retry RETRY.jsonl
      Join results back to requests by custom_id. Writes every request that has
      no successful result (error line, non-200 status, or missing entirely) to
      RETRY.jsonl so it can be resubmitted. Exits 1 if anything needs a retry.
"""
import argparse
import json
import os
import sys

SUPPORTED = {
    "/v1/responses", "/v1/chat/completions", "/v1/embeddings", "/v1/completions",
    "/v1/moderations", "/v1/images/generations", "/v1/images/edits",
}
MAX_LINES = 50_000
MAX_BYTES = 200 * 1024 * 1024


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if line.strip():
                yield n, line


def check(path):
    errors, ids, endpoints, models = [], set(), set(), set()
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        errors.append(f"file is {size / 1e6:.1f} MB; limit is 200 MB")
    count = 0
    for n, line in read_jsonl(path):
        count += 1
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {n}: invalid JSON ({e.msg})")
            continue
        cid = obj.get("custom_id")
        if not isinstance(cid, str) or not cid:
            errors.append(f"line {n}: missing custom_id")
        elif cid in ids:
            errors.append(f"line {n}: duplicate custom_id {cid!r}")
        else:
            ids.add(cid)
        if obj.get("method") != "POST":
            errors.append(f"line {n}: method must be POST")
        url = obj.get("url")
        endpoints.add(url)
        if url not in SUPPORTED:
            errors.append(f"line {n}: unsupported url {url!r}")
        body = obj.get("body")
        if not isinstance(body, dict):
            errors.append(f"line {n}: body must be an object")
            continue
        models.add(body.get("model"))
        if body.get("stream") is True:
            errors.append(f"line {n}: stream=true is not allowed in batches")
        if url == "/v1/moderations" and "input" not in body:
            errors.append(f"line {n}: moderations body needs input")
    if count == 0:
        errors.append("file has no requests")
    if count > MAX_LINES:
        errors.append(f"{count} requests; limit is {MAX_LINES} per batch")
    if len(endpoints) > 1:
        errors.append(f"mixed endpoints {sorted(map(str, endpoints))}; one per batch")
    if len(models) > 1:
        errors.append(f"mixed models {sorted(map(str, models))}; one per input file")
    for e in errors[:50]:
        print(f"ERROR {e}")
    if len(errors) > 50:
        print(f"... {len(errors) - 50} more errors")
    print(f"{count} requests, {size / 1e6:.2f} MB, endpoint={next(iter(endpoints), None)}, "
          f"model={next(iter(models), None)}: {'FAIL' if errors else 'OK'}")
    return 1 if errors else 0


def merge(inp, out, err, retry):
    requests = {}
    for _, line in read_jsonl(inp):
        obj = json.loads(line)
        requests[obj["custom_id"]] = line if line.endswith("\n") else line + "\n"
    ok, failed = set(), {}
    for path in [p for p in (out, err) if p]:
        for _, line in read_jsonl(path):
            obj = json.loads(line)
            cid = obj.get("custom_id")
            resp = obj.get("response") or {}
            if obj.get("error") or resp.get("status_code") != 200:
                code = (obj.get("error") or {}).get("code") or resp.get("status_code")
                failed[cid] = code
            else:
                ok.add(cid)
    missing = set(requests) - ok - set(failed)
    unknown = (ok | set(failed)) - set(requests)
    todo = [cid for cid in requests if cid not in ok]
    with open(retry, "w", encoding="utf-8") as fh:
        for cid in todo:
            fh.write(requests[cid])
    by_code = {}
    for code in failed.values():
        by_code[str(code)] = by_code.get(str(code), 0) + 1
    print(f"requests={len(requests)} succeeded={len(ok)} failed={len(failed)} "
          f"missing={len(missing)} unknown_ids={len(unknown)}")
    if by_code:
        print("failures by code: " + ", ".join(f"{k}={v}" for k, v in sorted(by_code.items())))
    print(f"wrote {len(todo)} request(s) to {retry}")
    return 1 if todo or unknown else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("input")
    m = sub.add_parser("merge")
    m.add_argument("input")
    m.add_argument("output")
    m.add_argument("errors", nargs="?")
    m.add_argument("--retry", required=True)
    a = p.parse_args()
    if a.cmd == "check":
        return check(a.input)
    return merge(a.input, a.output, a.errors, a.retry)


if __name__ == "__main__":
    sys.exit(main())
