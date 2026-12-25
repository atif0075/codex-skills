---
name: nmap-scanning
description: Runs authorized network scanning with nmap — host discovery, TCP/UDP port scans, service/version and OS detection, and NSE scripts — then interprets the results into a prioritized service inventory. Use when you have written permission to scan a network or host and need the right flags and a sane reading of the output. Not for scanning networks you do not own or lack authorization to assess.
license: MIT
---

# Nmap scanning

A scan is useful when it is accurate, scoped and read correctly. Default to the least
aggressive scan that answers the question, confirm what is actually listening, and turn
open ports into a prioritized list of things to look at — not a wall of output. Scan only
what you are authorized to scan.

## Gate 0 — authorization

Confirm written authorization and the exact in-scope IPs/ranges/hosts before scanning.
Scanning hosts you do not own or lack permission for is out of bounds — stop and ask if
scope is unclear. Nmap needs raw-socket/network access: Codex's sandbox usually blocks this
and most SYN/OS-detection scans need root/`sudo`, so call out when a step needs elevated
access or network and let the user run it if the sandbox refuses.

## Flag cheat sheet

| Goal | Command | Notes |
|---|---|---|
| Host discovery only | `nmap -sn 10.0.0.0/24` | Ping sweep, no port scan |
| Fast top ports | `nmap -T4 --top-ports 100 <target>` | Quick triage |
| Full TCP default scan | `nmap -sS -T4 -p- <target>` | SYN scan all 65535 ports (needs root) |
| Service + version | `nmap -sV <target>` | Fingerprint what listens |
| OS + version + scripts | `nmap -A <target>` | Loud; OS detect + default scripts + traceroute |
| UDP (slow, selective) | `nmap -sU --top-ports 50 <target>` | UDP is slow; limit ports |
| Default safe scripts | `nmap -sC <target>` | Equivalent to `--script=default` |
| Save all formats | `-oA <basename>` | Writes .nmap/.gnmap/.xml for later parsing |

A solid first pass on a host you may scan actively:

```bash
sudo nmap -sS -sV -T4 -p- --open -oA scans/host1 <target>   # all TCP ports, versions, open only
```

Then follow up selectively (UDP top ports, targeted NSE) rather than scanning everything
aggressively up front.

## Timing and stealth

- `-T0`–`-T2` are slow/quiet; `-T3` default; `-T4` fast on reliable networks; `-T5` can
  drop results. Use `-T4` for owned internal ranges; slow down on fragile or monitored ones.
- Respect any rate limits in the RoE. `--max-rate`/`--min-rate` cap packet rate when the
  network is sensitive. Do not treat a scan as a stress test.

## NSE scripts

Scripts extend nmap but some are intrusive. Know the categories:

- `safe` / `default` — fine to run on in-scope hosts.
- `vuln` — checks for known vulnerabilities (`--script vuln`); useful but can be noisy.
- `intrusive` / `dos` / `exploit` / `brute` — only with explicit RoE permission; `dos` and
  `exploit` can crash services. Never run these without written sign-off.

```bash
nmap -sV --script "default and safe" <target>      # conservative
nmap -p 443 --script ssl-enum-ciphers <target>     # targeted: TLS config
```

## Interpreting results

Do not hand over raw output. For each open port, record: port, protocol, service, version,
and why it matters. State types precisely:

- `open` = something is listening. `filtered` = a firewall dropped the probe (unknown).
  `closed` = reachable host, nothing listening. `open|filtered` = ambiguous (common on UDP).
- Service/version is a guess from banners — confirm anything you will act on. A version
  string is a lead to check advisories, not proof of a vulnerability.
- Flag the high-interest surface: management interfaces (SSH 22, RDP 3389, DBs 3306/5432/
  27017, Redis 6379, Elastic 9200), admin panels, outdated versions, and anything unexpected
  for the host's role.

## Verification

- Re-scan a surprising result with a different technique (`-sT` vs `-sS`, or a targeted
  `-p <port> -sV`) before reporting it; firewalls and rate limits cause false readings.
- Cross-check version→vulnerability claims against an advisory source; do not assert a CVE
  from a banner alone.
- Confirm your target list matches the authorized scope before every active scan.

## Output contract

```markdown
## Nmap scan — <scope> (<date>)
Authorization: <ref>. Command(s): <exact commands>. Files: scans/<basename>.*

### Service inventory
| Host | Port | Proto | Service | Version | Interest |
|------|------|-------|---------|---------|----------|
| 10.0.0.5 | 22/tcp | ssh | OpenSSH 8.2 | mgmt |
| 10.0.0.5 | 5432/tcp | postgres | 14.1 | DB exposed — check access |

### Leads / next steps
- <host:port> — <why> — <which skill / check next>
```

## Hard rules

- Scan only in-scope hosts, confirmed before each run. No scope → stop.
- Never run `dos`, `exploit` or `brute` NSE categories without explicit RoE permission.
- Keep rates within the RoE; a scan is reconnaissance, not a load test.
- Report port states precisely; never claim a vulnerability from a version banner alone.
