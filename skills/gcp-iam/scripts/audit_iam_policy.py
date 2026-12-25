#!/usr/bin/env python3
"""Flag risky bindings in a GCP IAM policy exported as JSON.

Usage:
    gcloud projects get-iam-policy PROJECT --format=json > policy.json
    python3 audit_iam_policy.py policy.json [--fail-on high|medium|low]

Reads a policy document ({"bindings": [...], "etag": ...}) and prints one line per
finding. Exits 1 when any finding meets the --fail-on severity (default: high),
2 on unreadable input, 0 otherwise. Standard library only.
"""
import argparse
import json
import sys

BASIC_ROLES = {"roles/owner", "roles/editor", "roles/viewer"}
PUBLIC_MEMBERS = {"allUsers", "allAuthenticatedUsers"}
# Roles that let the holder mint credentials for, or act as, other identities.
ESCALATION_ROLES = {
    "roles/iam.serviceAccountTokenCreator": "can mint tokens for any SA in scope",
    "roles/iam.serviceAccountUser": "can attach (actAs) any SA in scope to resources",
    "roles/iam.serviceAccountKeyAdmin": "can create long-lived SA keys",
    "roles/iam.workloadIdentityUser": "can impersonate SAs from federated identities",
    "roles/resourcemanager.projectIamAdmin": "can grant itself any role",
    "roles/iam.securityAdmin": "can change IAM policy",
    "roles/iam.roleAdmin": "can create custom roles with any permission",
}
RANK = {"low": 1, "medium": 2, "high": 3}


def audit(policy):
    findings = []
    for b in policy.get("bindings", []):
        role = b.get("role", "")
        members = b.get("members", [])
        cond = b.get("condition")
        cond_note = f" [condition: {cond.get('title', cond.get('expression', ''))}]" if cond else ""
        for m in members:
            if m in PUBLIC_MEMBERS:
                findings.append(("high", role, m, "public principal" + cond_note))
            if m.startswith("deleted:"):
                findings.append(("low", role, m, "binding for a deleted principal; remove it"))
            if role in BASIC_ROLES:
                sev = "high" if role != "roles/viewer" else "medium"
                if m.startswith("serviceAccount:") and m.endswith("-compute@developer.gserviceaccount.com"):
                    sev = "high"
                findings.append((sev, role, m, "basic role; replace with predefined roles" + cond_note))
            if role in ESCALATION_ROLES:
                sev = "medium" if cond else "high"
                findings.append((sev, role, m, "project-wide: " + ESCALATION_ROLES[role] + cond_note))
            if m.startswith("user:") and m.split("@")[-1] in {"gmail.com", "googlemail.com"}:
                findings.append(("medium", role, m, "consumer account; use a managed identity or group"))
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("policy_json")
    ap.add_argument("--fail-on", choices=list(RANK), default="high")
    args = ap.parse_args()
    try:
        with open(args.policy_json, encoding="utf-8") as f:
            policy = json.load(f)
    except (OSError, json.JSONDecodeError) as err:
        print(f"error: cannot read policy: {err}", file=sys.stderr)
        return 2
    findings = sorted(audit(policy), key=lambda x: -RANK[x[0]])
    total = sum(len(b.get("members", [])) for b in policy.get("bindings", []))
    print(f"bindings: {len(policy.get('bindings', []))}, role-member pairs: {total}, findings: {len(findings)}")
    for sev, role, member, why in findings:
        print(f"{sev.upper():6} {role:45} {member}  -- {why}")
    worst = max((RANK[s] for s, *_ in findings), default=0)
    return 1 if worst >= RANK[args.fail_on] else 0


if __name__ == "__main__":
    sys.exit(main())
