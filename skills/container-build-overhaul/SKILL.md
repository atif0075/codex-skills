---
name: container-build-overhaul
description: Overhauls a project's container images to be small, fast to build and safer - audits each Dockerfile, rebuilds it as a multi-stage build on a minimal or distroless base, orders layers and adds BuildKit cache and secret mounts, runs as non-root, generates an SBOM and scans for CVEs, and finishes with a measured before/after table of image size, layer count, cold and warm build time, and CVE counts by severity. Use when the user says "our Docker image is huge", "builds are slow", "make the image smaller", "use distroless", "the scanner shows hundreds of CVEs", "run the container as non-root", "add an SBOM", or is preparing images for a security review.
license: MIT
---

# Container Build Overhaul

Done well means: every image in scope builds from a multi-stage Dockerfile whose final
stage contains only what the app needs at runtime, runs as a non-root user, and has an
SBOM; and a before/after table measured on the same machine with the same commands shows
image size, layer count, cold build time, warm rebuild time and CVE counts (critical and
high, fixed and unfixed) for the old and new image. The app still passes its tests and a
smoke test against the new image. The work ends with `templates/report.md` filled in.

## Before you start

| Input | Why |
|---|---|
| The Dockerfile(s) and build context, and how CI builds them | Scope; CI changes |
| The runtime: language version, native dependencies, files read at runtime, ports, writable paths | What must survive in the final stage |
| How the app is started and health-checked (compose, Kubernetes manifests) | Smoke test, user/permissions |
| Docker with BuildKit (`docker buildx version`) | Cache mounts, SBOM attestations |
| A scanner: Trivy or Grype (Syft for SBOMs), installed or allowed to install | CVE counts and SBOM |
| Registry access if images are pushed with attestations | `--sbom`/`--provenance` need a push or the containerd image store |

Hard stop conditions, ask first:

- Pushing images to a shared registry or overwriting existing tags.
- Changing the base OS family (e.g. Debian to Alpine/musl) for apps with native
  dependencies; it changes runtime behaviour (DNS, locale, libc).
- Changing the UID/GID the container runs as when volumes or mounted secrets have
  existing ownership in production.
- Suppressing CVEs (`.trivyignore`, VEX statements). Each suppression needs a reason the
  user accepts.
- Changing CI workflows that publish or deploy images.

Read `AGENTS.md` for the build, test and run commands.

## Phase 1 - Inventory and baseline

```bash
# find every Dockerfile and what builds it
rg --files -g '*Dockerfile*' -g '*.dockerfile' -g 'Containerfile'
rg -n -e 'docker build' -e 'buildx' -e 'docker/build-push-action' -e 'kaniko' -e 'buildah' \
   .github .gitlab-ci.yml Makefile scripts 2>/dev/null
```

For each image, run the static audit and the measurement script on the current state:

```bash
python3 scripts/dockerfile_audit.py path/to/Dockerfile --context path/to/context \
  --markdown out/audit-before-api.md

bash scripts/image_metrics.sh --label before --context path/to/context \
  --dockerfile path/to/Dockerfile --tag api:before --scanner trivy \
  --out out/metrics-before-api.md
```

`image_metrics.sh` builds the image cold (`--no-cache`), rebuilds it warm (no changes),
then reports size, layer count, configured user, and CVE counts by severity from Trivy or
Grype JSON. Use `--dry-run` to print the commands first. Run it on an otherwise idle
machine, and run the before and after measurements on the same machine.

Also measure the rebuild after a one-line source change (the case developers hit most):
change a source file on a scratch branch, rebuild with the same command, record the time,
revert. That number shows whether dependency layers are cached correctly.

Exit gate: an audit and a metrics row for every image in scope, saved under `out/`.

## Phase 2 - Decide the target shape

Read `references/dockerfile-patterns.md` and choose per image:

| Decision | Options | Choose by |
|---|---|---|
| Final base | distroless (`gcr.io/distroless/...`), Chainguard/Wolfi, `-slim` Debian, `scratch` | Static binary: `static`/`scratch`. Needs a shell for debugging or init scripts: `-slim`. Interpreted runtime: distroless or Chainguard language image, if versions match |
| Build base | Full language image (`golang`, `node`, `python`, `eclipse-temurin` JDK) | Same OS family and libc as the final base |
| Dependency install | Lockfile-only layer + cache mount | Always |
| Non-root | `USER nonroot` / `USER 65532` (distroless), `USER 10001` with created user (slim) | Match volume ownership |
| Secrets during build | `RUN --mount=type=secret` | Never `ARG`/`ENV`/`COPY` for tokens |

Version match matters: distroless Python and Node images ship one interpreter version per
tag. A virtualenv built on `python:3.13-slim` will not run on an image with a different
Python. Check versions before choosing.

Exit gate: the target shape per image is written in the report plan and agreed with the
user where it changes the OS family or UID.

## Phase 3 - Rewrite in safe increments

Work in this order so each step is measurable and reversible:

1. `.dockerignore`: exclude `.git`, `node_modules`, build outputs, local env files, test
   artefacts. Smaller context, fewer cache busts, no leaked secrets.
2. Layer ordering: copy lockfiles, install dependencies, then copy source.
3. BuildKit cache mounts for package managers; secret mounts for private registries.
4. Multi-stage split: builder stage(s) and a minimal final stage that copies only the
   artefacts (binary, `dist/`, virtualenv, production `node_modules`).
5. Minimal/distroless final base and non-root user; exec-form `ENTRYPOINT`/`CMD`.
6. Pin base images by digest (`FROM image:tag@sha256:...`) and let Renovate/Dependabot
   update them. Hand off update automation to `$dependency-upgrades` if not present.

After each step: build, run the tests the project runs in the image (if any), run a smoke
test, and re-run `image_metrics.sh` with a new `--label`.

Smoke test, at minimum:

```bash
docker run --rm -d --name smoke -p 8080:8080 api:after
sleep 3
curl -fsS http://localhost:8080/healthz && echo OK
docker logs smoke | tail -20
docker exec smoke id 2>/dev/null || docker inspect -f '{{.Config.User}}' api:after   # distroless has no `id`
docker rm -f smoke
```

Check that the app can write where it needs to (temp dirs, caches) as the non-root user;
mount an `emptyDir`/tmpfs or set ownership in the build stage. If Kubernetes manifests
set `securityContext`, align `runAsUser`, `runAsNonRoot: true` and
`readOnlyRootFilesystem` with the image. Hand off manifest changes to
`$kubernetes-security`.

Exit gate per step: build passes, smoke test passes, metrics row recorded.

## Phase 4 - SBOM and CVE scan

Read `references/sbom-and-scanning.md` for options. Minimum:

```bash
# SBOM as a file (works without a registry)
syft api:after -o spdx-json=out/sbom-api.spdx.json

# CVE scan, counts by severity (also produced by image_metrics.sh)
trivy image --format json --output out/trivy-api-after.json api:after
trivy image --severity HIGH,CRITICAL --ignore-unfixed api:after
```

If images are pushed through BuildKit, also attach attestations at build time:
`docker buildx build --sbom=true --provenance=mode=max --push -t <registry>/api:<tag> .`

For remaining critical/high CVEs: fixed upstream means update the base or package;
unfixed means record it with the package, whether the vulnerable code is reachable (if
known), and the decision. Do not suppress without the user's agreement.

Wire the scan into CI as a gate only with the user's agreement on the policy (for example
fail on fixed critical CVEs). Hand off CI scanning details to `$container-scanning` and
supply-chain signing to `$supply-chain-security`.

Exit gate: SBOM file per image, scan JSON per image, and remaining critical/high CVEs
listed with a decision.

## Phase 5 - CI build cache

Local cache mounts do not persist across CI runners by default. Export the BuildKit cache:

```yaml
# GitHub Actions
- uses: docker/setup-buildx-action@v3
- uses: docker/build-push-action@v6
  with:
    context: .
    file: Dockerfile
    tags: ghcr.io/acme/api:${{ github.sha }}
    push: ${{ github.event_name != 'pull_request' }}
    cache-from: type=gha,scope=api
    cache-to: type=gha,mode=max,scope=api
```

For other CI, use a registry cache
(`--cache-from type=registry,ref=<repo>:buildcache --cache-to type=registry,ref=<repo>:buildcache,mode=max`).
Measure CI build time for the image job over several runs before and after; the
`ci-pipeline-speedup` Pro skill's history script works for that.

## Phase 6 - Proof

Fill `templates/report.md`:

- Per image: before/after size, layers, cold build, warm rebuild, code-change rebuild,
  user, CVEs by severity (fixed/unfixed), with the metrics files.
- Audit findings before and after.
- Smoke test output and test results against the new image.
- SBOM paths; remaining CVEs with decisions.
- Deviations from the target shape and why.

## Finding where the bytes are

Before rewriting, see which layers and files make the image big:

```bash
docker history --no-trunc --format '{{.Size}}\t{{.CreatedBy}}' api:before | head -20
dive api:before            # interactive layer explorer; use `dive --ci` for a non-interactive check
docker run --rm --entrypoint sh api:before -c 'du -xh / 2>/dev/null | sort -h | tail -25'
```

Usual suspects: build toolchains in the final image, package manager caches, `.git` and
test fixtures copied by `COPY . .`, dev dependencies, duplicated `node_modules`, source
maps, documentation and locale files from OS packages.

## Debugging a distroless image

No shell is the point, so plan how people will debug:

- Kubernetes: `kubectl debug -it <pod> --image=busybox:1.36 --target=<container>` attaches
  an ephemeral container that shares the process namespace.
- Locally: build the same Dockerfile with the `:debug` variant of the distroless base
  (adds busybox) under a separate tag; never ship it.
- Copy files out without a shell: `docker cp <container>:/app/config.json .`.

Write these into the repo's README or runbook as part of the change, so the first
incident does not end with someone switching back to a full base image.

## Keeping Dockerfiles from regressing

Once the overhaul is merged, add a cheap check so the next change does not undo it (ask
first; it is persistent CI configuration):

```yaml
# GitHub Actions step
- name: Dockerfile audit
  run: python3 scripts/dockerfile_audit.py Dockerfile --context . --strict
```

`--strict` fails only on error-severity findings (latest tags, root user, secret-looking
ARG/ENV). Copy the script into the repo's tooling folder first. Hadolint
(`hadolint Dockerfile`) is a widely used complementary linter if the team prefers an
external tool. Pair it with the image scan gate from Phase 4 and a base-image update bot.

## Per-runtime quick decisions

| Runtime | Final base | Watch for |
|---|---|---|
| Go, Rust (static) | `distroless/static` or `scratch` | CA certs and tzdata if using `scratch`; `CGO_ENABLED=0` |
| Node.js | `distroless/nodejs<major>` or `node:<v>-slim` | Native modules built on matching libc; production-only `node_modules` |
| Python | `python:<v>-slim` or distroless python3 with a matched interpreter | venv interpreter path; wheels with system libraries (`libpq`, `libxml2`) |
| JVM | `distroless/java<v>` or a JRE image | Container-aware memory flags; layered jars |
| .NET | `mcr.microsoft.com/dotnet/aspnet:<v>` (or its chiseled variants) | Globalization invariant mode if ICU is dropped |

## Pitfalls

- Measuring before and after on different machines or with different cache states.
- `COPY . .` before installing dependencies: every source change reinstalls everything.
- Copying the whole builder stage's `/app` into the final stage, bringing dev
  dependencies and source maps along.
- Alpine (musl) for Python wheels or Node native modules without testing; slower builds
  from source and runtime differences.
- Interpreter version mismatch between build stage and distroless runtime.
- Secrets passed with `ARG` or `ENV` end up in image history; use secret mounts.
- Non-root user that cannot write to the paths the app writes, discovered in production.
- Removing the shell and then relying on shell-form `CMD`, `sh -c` in health checks, or
  entrypoint scripts.
- Chasing CVE counts in packages the final image no longer contains; scan the final image,
  not the builder.
- `apt-get upgrade` in Dockerfiles as a CVE fix; update the base image instead.
- Tags without digests: the "same" base changes under you and builds stop being
  reproducible.
