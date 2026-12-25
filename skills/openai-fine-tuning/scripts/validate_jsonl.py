#!/usr/bin/env python3
"""Validate an OpenAI fine-tuning JSONL file (SFT chat format or DPO preference format).

Usage:
    python3 validate_jsonl.py train.jsonl --mode sft [--max-tokens 65536]
    python3 validate_jsonl.py prefs.jsonl --mode dpo

Checks every line, prints a summary, and exits 1 if any error is found.
Token counts are approximate (characters / 4); the API's own count is authoritative.
"""
import argparse
import hashlib
import json
import sys

ROLES = {"system", "developer", "user", "assistant", "tool"}


def text_of(msg):
    content = msg.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def check_messages(msgs, where, errors, require_final_assistant=True):
    if not isinstance(msgs, list) or not msgs:
        errors.append(f"{where}: messages must be a non-empty list")
        return 0
    chars = 0
    for i, m in enumerate(msgs):
        if not isinstance(m, dict):
            errors.append(f"{where}: message {i} is not an object")
            continue
        role = m.get("role")
        if role not in ROLES:
            errors.append(f"{where}: message {i} has invalid role {role!r}")
        has_tool_calls = bool(m.get("tool_calls"))
        body = text_of(m)
        if not body.strip() and not has_tool_calls:
            errors.append(f"{where}: message {i} ({role}) has empty content")
        if "weight" in m and m["weight"] not in (0, 1):
            errors.append(f"{where}: message {i} weight must be 0 or 1")
        chars += len(body) + len(json.dumps(m.get("tool_calls", "")))
    if require_final_assistant and msgs[-1].get("role") != "assistant":
        errors.append(f"{where}: last message must be from the assistant")
    return chars


def validate(path, mode, max_tokens):
    errors, warnings = [], []
    seen = {}
    count = 0
    token_total = 0
    longest = 0
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            where = f"line {n}"
            if not line.strip():
                errors.append(f"{where}: blank line")
                continue
            try:
                ex = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{where}: invalid JSON ({exc.msg})")
                continue
            count += 1
            if mode == "sft":
                chars = check_messages(ex.get("messages"), where, errors)
                if "tools" in ex and not isinstance(ex["tools"], list):
                    errors.append(f"{where}: tools must be a list")
            else:
                inp = ex.get("input", {})
                chars = check_messages(inp.get("messages"), where + " input", errors, require_final_assistant=False)
                if inp.get("messages") and inp["messages"][-1].get("role") == "assistant":
                    errors.append(f"{where}: input must not end with an assistant message")
                for key in ("preferred_output", "non_preferred_output"):
                    out = ex.get(key)
                    if not isinstance(out, list) or len(out) != 1 or out[0].get("role") != "assistant":
                        errors.append(f"{where}: {key} must be a list with one assistant message")
                    else:
                        chars += len(text_of(out[0]))
                if ex.get("preferred_output") == ex.get("non_preferred_output"):
                    errors.append(f"{where}: preferred and non-preferred outputs are identical")
            tokens = chars // 4 + 1
            token_total += tokens
            longest = max(longest, tokens)
            if tokens > max_tokens:
                errors.append(f"{where}: ~{tokens} tokens exceeds --max-tokens {max_tokens}")
            digest = hashlib.sha256(json.dumps(ex, sort_keys=True).encode()).hexdigest()
            if digest in seen:
                warnings.append(f"{where}: duplicate of line {seen[digest]}")
            else:
                seen[digest] = n
    if count < 10:
        errors.append(f"only {count} examples; the API requires at least 10")
    elif count < 50:
        warnings.append(f"{count} examples; 50-100 well-chosen examples is a better starting point")
    return count, token_total, longest, errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["sft", "dpo"], default="sft")
    ap.add_argument("--max-tokens", type=int, default=65536, help="per-example limit (check the model's docs)")
    args = ap.parse_args()
    try:
        count, total, longest, errors, warnings = validate(args.path, args.mode, args.max_tokens)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for w in warnings[:50]:
        print(f"warn: {w}")
    for e in errors[:100]:
        print(f"error: {e}")
    print(f"\n{args.path}: {count} examples, ~{total} tokens total, longest ~{longest} tokens")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
