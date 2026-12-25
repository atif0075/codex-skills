#!/usr/bin/env python3
"""Score an OpenAPI 3.x document for documentation completeness.

Usage: python3 openapi_doc_coverage.py <spec.json|spec.yaml> [--min PERCENT] [--max-gaps N]

Reads JSON with the standard library. YAML works only if PyYAML is importable; otherwise
bundle to JSON first (npx @redocly/cli bundle spec.yaml --ext json -o spec.json).
Exit codes: 0 coverage >= --min (default 80), 1 below threshold, 2 usage/parse error.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")


def load(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json" or text.lstrip().startswith("{"):
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError:
        raise SystemExit("error: YAML input needs PyYAML; convert to JSON first (see --help)")
    return yaml.safe_load(text)


class Score:
    def __init__(self) -> None:
        self.cats: dict[str, list[int]] = {}
        self.gaps: list[str] = []

    def check(self, cat: str, ok: bool, where: str, what: str) -> None:
        hit = self.cats.setdefault(cat, [0, 0])
        hit[1] += 1
        if ok:
            hit[0] += 1
        else:
            self.gaps.append(f"[{cat}] {where}: {what}")


def resolve(spec: dict, node):
    seen = 0
    while isinstance(node, dict) and "$ref" in node and seen < 20:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            return {}
        cur = spec
        for part in ref[2:].split("/"):
            cur = cur.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(cur, dict) else {}
        node, seen = cur, seen + 1
    return node if isinstance(node, dict) else {}


def has_example(spec: dict, media: dict) -> bool:
    if media.get("example") is not None or media.get("examples"):
        return True
    schema = resolve(spec, media.get("schema", {}))
    return schema.get("example") is not None or bool(schema.get("examples"))


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 2
    minimum, max_gaps = 80.0, 60
    if "--min" in argv:
        minimum = float(argv[argv.index("--min") + 1])
    if "--max-gaps" in argv:
        max_gaps = int(argv[argv.index("--max-gaps") + 1])
    path = Path(argv[0])
    try:
        spec = load(path)
    except (OSError, ValueError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(spec, dict) or "openapi" not in spec:
        print("error: not an OpenAPI 3.x document (missing 'openapi' key)", file=sys.stderr)
        return 2

    s = Score()
    info = spec.get("info", {})
    s.check("info", bool(info.get("description")), "info", "missing description")
    has_global_security = bool(spec.get("security"))
    s.check("security", bool(spec.get("components", {}).get("securitySchemes")), "components", "no securitySchemes defined")
    tag_docs = {t.get("name"): t.get("description") for t in spec.get("tags", []) if isinstance(t, dict)}

    for route, item in spec.get("paths", {}).items():
        item = resolve(spec, item)
        shared_params = item.get("parameters", [])
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            where = f"{method.upper()} {route}"
            s.check("operations", bool(op.get("summary")), where, "missing summary")
            s.check("operations", bool(op.get("description")), where, "missing description")
            s.check("operations", bool(op.get("operationId")), where, "missing operationId")
            s.check("operations", bool(op.get("tags")), where, "no tags")
            for tag in op.get("tags", []):
                tag_docs.setdefault(tag, None)
            s.check("security", "security" in op or has_global_security, where, "no security requirement (add security: [] if intentionally public)")

            for p in shared_params + op.get("parameters", []):
                p = resolve(spec, p)
                s.check("parameters", bool(p.get("description")), f"{where} param '{p.get('name')}'", "missing description")

            body = resolve(spec, op.get("requestBody", {}))
            for ctype, media in body.get("content", {}).items():
                s.check("examples", has_example(spec, media), f"{where} request {ctype}", "no example")

            responses = op.get("responses", {})
            codes = [str(c) for c in responses]
            s.check("errors", any(c.startswith("4") or c == "default" for c in codes), where, "no 4xx or default response documented")
            for code, resp in responses.items():
                resp = resolve(spec, resp)
                for ctype, media in resp.get("content", {}).items():
                    if str(code).startswith("2"):
                        s.check("examples", has_example(spec, media), f"{where} {code} {ctype}", "no example")

    for name, schema in spec.get("components", {}).get("schemas", {}).items():
        schema = resolve(spec, schema)
        for prop, pdef in (schema.get("properties") or {}).items():
            pdef_resolved = pdef if "$ref" not in pdef else resolve(spec, pdef)
            ok = bool(pdef.get("description") or pdef_resolved.get("description"))
            s.check("properties", ok, f"schemas.{name}.{prop}", "missing description")

    for tag, desc in tag_docs.items():
        s.check("tags", bool(desc), f"tag '{tag}'", "no tag description")

    hit = sum(v[0] for v in s.cats.values())
    total = sum(v[1] for v in s.cats.values()) or 1
    pct = 100.0 * hit / total
    print(f"OpenAPI {spec.get('openapi')} - {path}")
    for cat, (h, t) in sorted(s.cats.items()):
        print(f"  {cat:<11} {h:>4}/{t:<4} {100.0 * h / t:5.1f}%")
    print(f"  {'overall':<11} {hit:>4}/{total:<4} {pct:5.1f}%  (threshold {minimum:.0f}%)")
    if s.gaps:
        print(f"\nGaps ({len(s.gaps)}):")
        for g in s.gaps[:max_gaps]:
            print(f"  - {g}")
        if len(s.gaps) > max_gaps:
            print(f"  ... {len(s.gaps) - max_gaps} more (raise --max-gaps)")
    return 0 if pct >= minimum else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
