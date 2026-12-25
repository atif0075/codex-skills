#!/usr/bin/env python3
"""Flag risky pod and container settings in `kubectl ... -o json` output.

Usage:
    kubectl get pods -A -o json > pods.json
    python3 scripts/audit_pods.py pods.json
    kubectl get deploy,sts,ds,cronjob,job -A -o json | python3 scripts/audit_pods.py -
    python3 scripts/audit_pods.py pods.json --min-severity high --skip-ns kube-system

Accepts a List of Pods or of workload objects (Deployment, StatefulSet, DaemonSet,
ReplicaSet, Job, CronJob). Checks follow the Pod Security Standards "restricted"
profile plus a few operational rules. Exit 1 if any finding at or above
--fail-on (default high) remains. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SEV = {"low": 1, "medium": 2, "high": 3, "critical": 4}
DANGEROUS_CAPS = {"SYS_ADMIN", "NET_ADMIN", "SYS_PTRACE", "SYS_MODULE", "NET_RAW", "ALL", "BPF", "DAC_READ_SEARCH"}


def pod_spec(obj: dict) -> dict | None:
    kind = obj.get("kind")
    spec = obj.get("spec", {})
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        return spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec")
    return spec.get("template", {}).get("spec")


def audit(obj: dict) -> list[tuple[str, str, str]]:
    """Return (severity, container or '-', message) findings for one object."""
    spec = pod_spec(obj)
    if not spec:
        return []
    out: list[tuple[str, str, str]] = []
    psc = spec.get("securityContext", {}) or {}

    for key, sev in (("hostNetwork", "high"), ("hostPID", "high"), ("hostIPC", "high")):
        if spec.get(key):
            out.append((sev, "-", f"{key}: true"))
    for vol in spec.get("volumes", []) or []:
        if "hostPath" in vol:
            path = vol["hostPath"].get("path", "?")
            sev = "critical" if path in ("/", "/var/run/docker.sock", "/run/containerd/containerd.sock", "/etc", "/proc") else "high"
            out.append((sev, "-", f"hostPath volume {vol.get('name')} -> {path}"))
    if spec.get("automountServiceAccountToken") is not False:
        out.append(("low", "-", "service account token auto-mounted (set automountServiceAccountToken: false if the app never calls the API)"))
    if (psc.get("seccompProfile") or {}).get("type") not in ("RuntimeDefault", "Localhost"):
        pod_seccomp_missing = True
    else:
        pod_seccomp_missing = False

    containers = [("", c) for c in spec.get("containers", []) or []]
    containers += [("init:", c) for c in spec.get("initContainers", []) or []]
    for prefix, c in containers:
        name = prefix + c.get("name", "?")
        sc = c.get("securityContext", {}) or {}
        image = c.get("image", "")
        if sc.get("privileged"):
            out.append(("critical", name, "privileged: true"))
        if sc.get("allowPrivilegeEscalation") is not False:
            out.append(("medium", name, "allowPrivilegeEscalation not set to false"))
        run_as_non_root = sc.get("runAsNonRoot", psc.get("runAsNonRoot"))
        run_as_user = sc.get("runAsUser", psc.get("runAsUser"))
        if run_as_user == 0:
            out.append(("high", name, "runAsUser: 0 (root)"))
        elif not run_as_non_root and run_as_user is None:
            out.append(("medium", name, "runAsNonRoot not true and no runAsUser: may run as root"))
        caps = sc.get("capabilities", {}) or {}
        added = set(caps.get("add", []) or [])
        if added & DANGEROUS_CAPS:
            out.append(("high", name, f"adds capabilities {sorted(added & DANGEROUS_CAPS)}"))
        if "ALL" not in (caps.get("drop", []) or []):
            out.append(("medium", name, "capabilities.drop does not include ALL"))
        if pod_seccomp_missing and (sc.get("seccompProfile") or {}).get("type") not in ("RuntimeDefault", "Localhost"):
            out.append(("medium", name, "no RuntimeDefault seccompProfile"))
        if not sc.get("readOnlyRootFilesystem"):
            out.append(("low", name, "root filesystem writable"))
        if "@sha256:" not in image and (image.endswith(":latest") or ":" not in image.rsplit("/", 1)[-1]):
            out.append(("medium", name, f"mutable image reference {image!r} (latest or no tag)"))
        if not prefix:
            res = c.get("resources", {}) or {}
            if not (res.get("limits") or {}).get("memory"):
                out.append(("low", name, "no memory limit"))
            if not (res.get("requests") or {}):
                out.append(("low", name, "no resource requests"))
        for env in c.get("env", []) or []:
            n = env.get("name", "").upper()
            if "value" in env and any(k in n for k in ("PASSWORD", "SECRET", "TOKEN", "API_KEY")):
                out.append(("high", name, f"plain-text env var {env['name']} looks like a secret (use secretKeyRef)"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="kubectl JSON output, or - for stdin")
    ap.add_argument("--min-severity", choices=SEV, default="low", help="hide findings below this level")
    ap.add_argument("--fail-on", choices=SEV, default="high", help="exit 1 if a finding at or above this level exists")
    ap.add_argument("--skip-ns", action="append", default=[], help="namespace to ignore (repeatable)")
    args = ap.parse_args()

    try:
        data = json.load(sys.stdin if args.file == "-" else open(args.file, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read JSON: {exc}", file=sys.stderr)
        return 2
    items = data.get("items", [data]) if isinstance(data, dict) else []

    counts: Counter[str] = Counter()
    worst = 0
    seen_owned = 0
    for obj in items:
        meta = obj.get("metadata", {})
        ns = meta.get("namespace", "-")
        if ns in args.skip_ns:
            continue
        if obj.get("kind") == "Pod" and meta.get("ownerReferences"):
            seen_owned += 1
        findings = [f for f in audit(obj) if SEV[f[0]] >= SEV[args.min_severity]]
        if not findings:
            continue
        print(f"{obj.get('kind')} {ns}/{meta.get('name')}")
        for sev, cname, msg in sorted(findings, key=lambda f: -SEV[f[0]]):
            print(f"  [{sev.upper():8}] {cname:20} {msg}")
            counts[sev] += 1
            worst = max(worst, SEV[sev])
    print("\nSummary: " + (", ".join(f"{counts[s]} {s}" for s in ("critical", "high", "medium", "low") if counts[s]) or "no findings"))
    if seen_owned:
        print(f"Note: {seen_owned} pods are owned by controllers; fix the Deployment/StatefulSet/etc., not the pod.")
    return 1 if worst >= SEV[args.fail_on] else 0


if __name__ == "__main__":
    sys.exit(main())
