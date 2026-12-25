#!/usr/bin/env python3
"""Offline least-privilege lint for AWS IAM policy JSON files.

Usage: python3 iam_policy_lint.py <policy.json> [more.json ...]

Accepts identity policies, resource policies and role trust policies, either as a
bare policy document or wrapped as {"PolicyDocument": {...}} / {"AssumeRolePolicyDocument": {...}}.
Prints one line per finding and exits 1 if any HIGH finding exists, 2 on unreadable input.
This complements, and does not replace, IAM Access Analyzer validate-policy.
"""
import json
import sys

WRITE_VERBS = ("Put", "Delete", "Create", "Update", "Attach", "Detach", "Pass", "Set",
               "Modify", "Remove", "Add", "Terminate", "Run", "Invoke", "Send", "Publish",
               "Write", "Tag", "Untag", "Replace", "Restore", "Start", "Stop", "Encrypt",
               "Decrypt", "Assume")
ESCALATION = {"iam:createpolicyversion", "iam:setdefaultpolicyversion", "iam:attachrolepolicy",
              "iam:attachuserpolicy", "iam:putrolepolicy", "iam:putuserpolicy",
              "iam:createaccesskey", "iam:updateassumerolepolicy", "iam:createloginprofile",
              "iam:updateloginprofile", "iam:addusertogroup", "iam:attachgrouppolicy",
              "iam:putgrouppolicy", "lambda:updatefunctioncode"}


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def unwrap(doc):
    for key in ("PolicyDocument", "AssumeRolePolicyDocument", "policyDocument"):
        if isinstance(doc, dict) and key in doc:
            inner = doc[key]
            return json.loads(inner) if isinstance(inner, str) else inner
    return doc


def is_write(action):
    if ":" not in action:
        return action == "*"
    verb = action.split(":", 1)[1]
    return verb == "*" or verb.startswith(WRITE_VERBS)


def cond_keys(stmt):
    keys = set()
    for _op, body in (stmt.get("Condition") or {}).items():
        if isinstance(body, dict):
            keys.update(k.lower() for k in body)
    return keys


def lint(doc):
    out = []
    if doc.get("Version") != "2012-10-17":
        out.append(("MEDIUM", "-", 'Version is not "2012-10-17"; policy variables will not resolve'))
    for i, s in enumerate(as_list(doc.get("Statement"))):
        sid = s.get("Sid") or f"#{i}"
        if s.get("Effect") != "Allow":
            continue
        actions = [a.lower() for a in as_list(s.get("Action"))]
        resources = as_list(s.get("Resource"))
        ck = cond_keys(s)
        principal = s.get("Principal")
        if "NotAction" in s:
            out.append(("HIGH", sid, "Allow with NotAction grants every action not listed, including future ones"))
        if "NotResource" in s:
            out.append(("HIGH", sid, "Allow with NotResource grants access to every other resource"))
        if "*" in actions:
            out.append(("HIGH", sid, 'Action "*" grants full administrator access'))
        for a in actions:
            if a.endswith(":*") and a != "*":
                out.append(("HIGH", sid, f'Service wildcard "{a}"; list the specific actions'))
        if "*" in resources and not ck and any(is_write(a) for a in as_list(s.get("Action"))):
            out.append(("HIGH", sid, 'Write actions on Resource "*" with no Condition'))
        esc = sorted(set(actions) & ESCALATION)
        if esc:
            out.append(("HIGH", sid, "Privilege-escalation capable actions: " + ", ".join(esc)))
        if "iam:passrole" in actions or "iam:*" in actions:
            if "*" in resources or "iam:passedtoservice" not in ck:
                out.append(("HIGH", sid, "iam:PassRole should name role ARNs and use iam:PassedToService"))
        if principal is not None:
            pvals = [principal] if principal == "*" else [
                v for vals in (principal.values() if isinstance(principal, dict) else []) for v in as_list(vals)]
            if "*" in pvals and not ck & {"aws:principalorgid", "aws:sourcearn", "aws:sourceaccount",
                                          "aws:sourcevpce", "aws:principalarn", "aws:sourcevpc"}:
                out.append(("HIGH", sid, 'Principal "*" without an org, source or VPC endpoint condition'))
            fed = as_list(principal.get("Federated")) if isinstance(principal, dict) else []
            if any("oidc-provider" in f or "token.actions.githubusercontent.com" in f for f in fed):
                if not any(k.endswith(":sub") for k in ck):
                    out.append(("HIGH", sid, "OIDC trust without a :sub condition lets any repo or workload assume the role"))
            aws_p = as_list(principal.get("AWS")) if isinstance(principal, dict) else []
            if "sts:assumerole" in actions and any(":root" in p or p.isdigit() for p in aws_p):
                if "sts:externalid" not in ck and "aws:principalarn" not in ck:
                    out.append(("MEDIUM", sid, "Cross-account trust of a whole account; consider sts:ExternalId or aws:PrincipalArn"))
    return out


def main(paths):
    if not paths:
        print(__doc__.strip().splitlines()[2])
        return 2
    high = False
    for p in paths:
        try:
            with open(p, encoding="utf-8") as fh:
                doc = unwrap(json.load(fh))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"{p}: ERROR cannot read policy: {exc}")
            return 2
        findings = lint(doc)
        if not findings:
            print(f"{p}: OK no findings")
        for sev, sid, msg in findings:
            high |= sev == "HIGH"
            print(f"{p}: {sev} [{sid}] {msg}")
    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
