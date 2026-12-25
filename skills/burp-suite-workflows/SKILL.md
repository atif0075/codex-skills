---
name: burp-suite-workflows
description: Drives Burp Suite for authorized web/API testing — proxy capture, Repeater for manual request tampering, Intruder for parameter fuzzing, scope and match/replace, decoder and the scanner — with concrete workflows for IDOR, auth and injection checks. Use when you have written permission to test a target and are working in Burp. Not for testing targets you lack authorization to assess.
license: MIT
---

# Burp Suite workflows

Burp is only as useful as your discipline with scope and Repeater. The point is to capture
real traffic, isolate one request, and change exactly one thing at a time to prove a
finding. Work only inside written authorization.

## Gate 0 — authorization and scope

Confirm written authorization and the exact in-scope hosts before sending traffic. Then set
Burp's **Target scope** to those hosts and enable "proxy only in-scope items" — this keeps
you from accidentally tampering with out-of-scope or third-party traffic. If authorization
is missing or ambiguous, stop and ask. Burp needs network access to the target; Codex's
sandbox may require approval for that. For the overall engagement rules, follow
pentest-methodology and web-app-pentest.

## Setup

1. Start Burp; configure the browser to use the Burp proxy (built-in Chromium is simplest)
   and install Burp's CA cert so HTTPS intercepts cleanly.
2. Set **Proxy > Options** intercept rules to pause only on in-scope requests; otherwise
   browsing is painful. Turn intercept off and work from the HTTP history mostly.
3. Define scope in **Target > Scope** with host/path include rules; exclude logout and
   destructive endpoints you do not want to hit accidentally.

## Tool-by-tool

| Tool | Use it for | Key move |
|---|---|---|
| Proxy / HTTP history | Capture everything the app does | Filter by in-scope; right-click → send to Repeater/Intruder |
| Repeater | Manual, one-variable-at-a-time tampering | Duplicate a tab per hypothesis; change one field, resend, diff |
| Intruder | Fuzzing a position (IDs, params, payloads) | Sniper for one position; cluster bomb for combos; throttle rate |
| Decoder / Inspector | Decode/encode tokens, base64, URL, JWT | Inspect and edit JWT claims before replay |
| Comparer | Diff two responses | Confirm auth bypass by diffing allowed vs tampered response |
| Scanner (Pro) | Automated passive/active scan of in-scope | Passive always on; active only within RoE and rate limits |
| Match and Replace | Rewrite headers/body across all traffic | Swap a session cookie to test as another user |

## Concrete workflows

**IDOR / BOLA with Repeater.** Capture a request that fetches an object by ID as user A.
Send to Repeater. In a second Repeater tab, replace A's session cookie/token with user B's
(or use Match and Replace to swap it globally) and change the object ID to A's. Resend; if
B receives A's object, that is a confirmed BOLA. Use Comparer to diff the two responses.

**Forced browsing / function-level auth.** Take an admin-only request, send to Repeater,
replace the admin token with a normal user's, resend. A 200 where you expect 403 is a
finding.

**Parameter fuzzing with Intruder.** Send a request to Intruder, mark the target parameter
as the payload position (Sniper). Load a payload list (SQLi probes, XSS markers, numeric
ID ranges). **Throttle** the request rate (Resource pool → set a delay) to stay within RoE.
Sort results by status code and response length to spot the outlier that behaves
differently.

**JWT tampering.** Copy the token into Decoder/Inspector, decode the payload, edit a claim
(`sub`, `role`), test `alg:none` by stripping the signature, and replay in Repeater.
Confirm whether the server verifies the signature — if a modified token is accepted, that
is critical.

**Automating the session for Intruder.** When requests need a fresh CSRF token or login,
use a session-handling rule (macro) so Intruder requests stay authenticated instead of
hitting the login page.

**Open redirect / SSRF via Match and Replace.** When an app echoes a `redirect`/`next`
parameter or fetches a URL server-side, use Repeater to swap in a controlled callback host
(within scope) and watch for the redirect in the response or the inbound request at your
listener (Burp Collaborator in Pro, or any in-scope host you control). One request confirms
the behavior — no need to chain further unless the RoE covers it.

## Extensions worth having

Keep the set small; each adds noise. The high-value ones from the BApp Store:

| Extension | Use |
|---|---|
| Autorize | Automates access-control testing — replays every request with a low-priv session and flags where authorization is missing |
| JWT Editor | Decode, edit and re-sign JWTs; test `alg` confusion and key attacks in-line |
| Param Miner | Discovers hidden/unlinked parameters and headers (cache poisoning, host-header) |
| Logger++ | Searchable, filterable log of all traffic — better evidence trail than raw history |

Autorize is the fastest path to BOLA/function-level findings: set the low-priv session
cookie once and browse as admin; it marks each request red (bypassed), green (enforced) or
amber (needs review). Confirm every red manually in Repeater before reporting it.

## Discipline

- One variable per Repeater resend. If you change the ID *and* the token, you cannot tell
  which mattered. Keep a Repeater tab per hypothesis and name them.
- Save the Burp project file; it is your evidence. Export relevant req/resp pairs for the
  report (mask tokens/PII).
- Keep Intruder rates low and avoid list/bulk endpoints that could mass-mutate data.
- Never run active scan on out-of-scope hosts — scope confines it, but verify before you
  click "Scan".

## Verification

- Reproduce each finding manually in Repeater after the scanner flags it; the scanner has
  false positives. State the one-sentence impact.
- Re-send with the original (untampered) request to confirm the baseline behavior differs.

## Output contract

Fold findings into the engagement report (security-audit-report / web-app-pentest). Per
finding record: the Repeater request (tampered and baseline), the response diff, and the
exact tampering step so another tester can reproduce it in Burp.

## Hard rules

- Scope first. Active scan and Intruder only against in-scope hosts, within rate limits.
- Throttle Intruder; never use it to brute-force or flood a target beyond the RoE.
- Mask session tokens and PII in any exported evidence.
- No authorization → do not capture or send traffic. Stop and ask.
