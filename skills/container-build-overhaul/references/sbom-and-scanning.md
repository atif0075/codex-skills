# SBOM and vulnerability scanning

## SBOM options

| Method | Command | Output | Needs |
|---|---|---|---|
| Syft on a local image | `syft api:after -o spdx-json=out/sbom.spdx.json` (also `cyclonedx-json`) | File | Syft installed |
| BuildKit attestation | `docker buildx build --sbom=true --provenance=mode=max --push -t REG/api:TAG .` | Attached to the image in the registry | Push, or the containerd image store |
| Inspect attached SBOM | `docker buildx imagetools inspect REG/api:TAG --format '{{ json .SBOM }}'` | JSON | Registry access |
| Trivy | `trivy image --format spdx-json --output out/sbom.spdx.json api:after` | File | Trivy |
| Docker Scout | `docker scout sbom api:after` | Stdout | Docker Scout |

Keep the SBOM with the build artefacts (CI artifact or registry attestation) so it can be
matched to the exact image digest later.

## Scanning

### Trivy

```bash
trivy image --format json --output out/trivy.json api:after          # full results
trivy image --severity HIGH,CRITICAL api:after                      # readable table
trivy image --severity CRITICAL --ignore-unfixed --exit-code 1 api:after   # CI gate example
trivy config Dockerfile                                              # misconfiguration checks
```

Count by severity from the JSON (what `image_metrics.sh` does):

```bash
python3 -c '
import json,sys,collections
d=json.load(open(sys.argv[1])); c=collections.Counter()
for r in d.get("Results",[]):
    for v in r.get("Vulnerabilities") or []:
        c[(v["Severity"], "fixed" if v.get("FixedVersion") else "unfixed")]+=1
print(dict(c))' out/trivy.json
```

### Grype

```bash
grype api:after -o json > out/grype.json
grype api:after --fail-on critical --only-fixed
grype sbom:out/sbom.spdx.json     # scan an existing SBOM
```

### Comparing before and after fairly

- Same scanner, same version, same vulnerability database date (update the DB, then scan
  both images back to back). Record the scanner version and DB date in the report.
- Report fixed and unfixed separately. Unfixed CVEs in a base image are not actionable
  by the team except by switching base.
- Report per severity, not just a total; a large drop in low/negligible counts is not the
  same as removing a critical.

## Triage of remaining critical/high findings

| Situation | Action |
|---|---|
| Fixed version exists in base image update | Update the base (digest bump); rebuild |
| Fixed version exists in an app dependency | Upgrade the dependency (lockfile change), run tests |
| Package not needed at runtime | Remove it from the final stage |
| Unfixed, package needed | Record; consider a different base; reassess on DB updates |
| Not reachable / not applicable | Only with evidence; record as a VEX statement or ignore entry with the reason and an expiry date, after the user agrees |

Trivy ignore file with expiry:

```
# .trivyignore.yaml
vulnerabilities:
  - id: CVE-2026-00000
    paths: ["usr/lib/x86_64-linux-gnu/libexample.so.1"]
    statement: "Function not used; see issue #123"
    expired_at: 2027-01-31
```

## CI gate policy examples (agree with the user)

- Fail the build on critical CVEs with a fix available; report everything else.
- Block deploys if the image has no SBOM attestation.
- Weekly rescans of deployed images, because new CVEs appear for unchanged images.

Hand off CI wiring to `$container-scanning` and signing/provenance verification
(cosign, policy controllers) to `$supply-chain-security`.
