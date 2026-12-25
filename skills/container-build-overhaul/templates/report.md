# Container build overhaul report: <repo>

Prepared: <YYYY-MM-DD>  
Measurement machine: <OS, CPU, Docker version>; scanner: <trivy/grype version>, DB updated <date>  
Images in scope: <list>

## 1. Before / after summary

Source: `scripts/image_metrics.sh` outputs in `out/` (same machine, same commands)

| Image | Label | Size MB | Layers | User | Cold build s | Warm rebuild s | Code-change rebuild s | Critical (fixed) | High (fixed) | Medium | Low |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| api | before | | | | | | | | | | |
| api | after | | | | | | | | | | |

## 2. Target shape per image

| Image | Build base | Final base (digest) | Runtime user | Notes (OS family change, UID change, approvals) |
|---|---|---|---|---|

## 3. Dockerfile audit

| Image | Errors before | Errors after | Warnings before | Warnings after | Audit files |
|---|---:|---:|---:|---:|---|

## 4. Changes, in order

| # | Image | Change | Commit | Size after step MB | Warm rebuild s | Smoke test |
|---:|---|---|---|---:|---:|---|

## 5. Verification

- Tests run against the new image: <command, result>
- Smoke test output: <curl output, logs excerpt, user check>
- Kubernetes/compose alignment: <securityContext, volumes, writable paths>

## 6. SBOM and vulnerabilities

| Image | SBOM file / attestation | Scan file |
|---|---|---|

Remaining critical/high findings:

| Image | CVE | Package | Fixed version? | Decision | Approved by | Review date |
|---|---|---|---|---|---|---|

## 7. CI build

| Job | Median build time before (n runs) | After (n runs) | Cache backend |
|---|---:|---:|---|

## 8. Open items

| Item | Owner | Due |
|---|---|---|
