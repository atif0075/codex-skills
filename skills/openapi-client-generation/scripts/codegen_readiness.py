#!/usr/bin/env python3
"""Check an OpenAPI 3.x document for problems that produce bad generated clients.

Usage: python3 codegen_readiness.py <spec.json | spec.yaml>
YAML needs PyYAML if installed; otherwise convert first, for example
  npx @redocly/cli bundle openapi.yaml --ext json -o openapi.json

Checks: missing or duplicate operationIds, operationIds that are not identifiers,
inline object schemas in request/response bodies (anonymous generated types),
unresolved local $refs, and missing 2xx responses. Exits 1 on errors.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load(path: Path):
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError:
            sys.exit("error: PyYAML not installed; convert the spec to JSON first (see --help)")
        return yaml.safe_load(text)
    return json.loads(text)


def resolve(doc, ref: str):
    if not ref.startswith("#/"):
        return True  # external refs are out of scope
    node = doc
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def walk_refs(doc, node, where, errors):
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and not resolve(doc, ref):
            errors.append(f"{where}: unresolved $ref {ref}")
        for k, v in node.items():
            walk_refs(doc, v, f"{where}/{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk_refs(doc, v, f"{where}[{i}]", errors)


def inline_object(schema) -> bool:
    if not isinstance(schema, dict) or "$ref" in schema:
        return False
    if schema.get("type") == "object" and schema.get("properties"):
        return True
    if schema.get("type") == "array":
        return inline_object(schema.get("items"))
    return False


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 2
    doc = load(Path(argv[0]))
    errors: list[str] = []
    warnings: list[str] = []

    version = str(doc.get("openapi", ""))
    if not version.startswith("3."):
        errors.append(f"expected an OpenAPI 3.x document, got openapi={version or 'missing'} (Swagger 2.0 needs conversion)")

    seen: dict[str, str] = {}
    ops = 0
    for path, item in (doc.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            ops += 1
            label = f"{method.upper()} {path}"
            op_id = op.get("operationId")
            if not op_id:
                errors.append(f"{label}: missing operationId (generators invent unstable names)")
            else:
                if op_id in seen:
                    errors.append(f"{label}: duplicate operationId '{op_id}' (also {seen[op_id]})")
                seen[op_id] = label
                if not IDENT.match(op_id):
                    warnings.append(f"{label}: operationId '{op_id}' is not a plain identifier")
            responses = op.get("responses") or {}
            if not any(str(code).startswith("2") for code in responses):
                warnings.append(f"{label}: no 2xx response defined; return type will be unknown")
            for code, resp in responses.items():
                for mt, media in ((resp or {}).get("content") or {}).items():
                    if inline_object((media or {}).get("schema")):
                        warnings.append(f"{label} {code} {mt}: inline object schema; move it to components/schemas")
            body = ((op.get("requestBody") or {}).get("content") or {})
            for mt, media in body.items():
                if inline_object((media or {}).get("schema")):
                    warnings.append(f"{label} requestBody {mt}: inline object schema; move it to components/schemas")

    walk_refs(doc, doc, "#", errors)

    for w in warnings:
        print(f"warn:  {w}")
    for e in errors:
        print(f"error: {e}")
    print(f"\n{ops} operations, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
