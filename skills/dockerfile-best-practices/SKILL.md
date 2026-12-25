---
name: dockerfile-best-practices
description: Writes and reviews production Dockerfiles - multi-stage builds, pinned base images, BuildKit cache and secret mounts, non-root users, exec-form entrypoints, .dockerignore and healthchecks - for Node, Python, Go, Java and static sites. Use when creating a Dockerfile, when builds are slow because every change reinstalls dependencies, when an image is huge or runs as root, when a scanner flags the base image, or when reviewing a Dockerfile in a pull request.
license: MIT
---

# Dockerfile best practices

A good Dockerfile builds reproducibly from a pinned base, rebuilds in seconds when only
source code changes, ships only runtime files, runs as a non-root user, and stops cleanly
on SIGTERM. Measure each of those; do not assume them.

## Before writing anything

1. Read `AGENTS.md`, the lockfile (`package-lock.json`, `pnpm-lock.yaml`, `uv.lock`,
   `poetry.lock`, `go.sum`) and how the app is started today (Procfile, `package.json`
   scripts, systemd unit). The container must run the same command.
2. Check for an existing `Dockerfile`, `.dockerignore`, `compose.yaml` and CI build step.
   Keep image names, build args and target names that CI already depends on.
3. Note the runtime needs: native libraries (libpq, libvips), port, writable paths,
   environment variables, and whether the app handles SIGTERM itself.
4. Run `python3 scripts/dockerfile_audit.py Dockerfile` on an existing file to get a
   quick list of problems before editing.

Building and pulling base images needs network and a running Docker daemon. In a Codex
sandbox with network off, write and lint the file, then ask the user to run the build or
approve network access.

## Base image choice

| Need | Default | Notes |
|---|---|---|
| Node app | `node:22-bookworm-slim` (build) and same slim for runtime | Alpine uses musl; native modules (sharp, bcrypt, prisma engines) break or need rebuilds |
| Python app | `python:3.13-slim-bookworm` | Use `uv` or pip wheels in a builder stage; avoid compilers in runtime |
| Go, Rust static binary | build on `golang:1.25` / `rust:1-slim`, run on `gcr.io/distroless/static-debian12:nonroot` | `CGO_ENABLED=0` for Go; distroless has no shell, so no `RUN` in that stage |
| JVM | `eclipse-temurin:21-jre` | Use a JRE, not a JDK, at runtime; set `-XX:MaxRAMPercentage=75` |
| Static frontend | build in node, serve with `nginxinc/nginx-unprivileged:stable-alpine` | Listens on 8080 as non-root |

Pin the tag to a minor version at least. For strict reproducibility pin the digest too:
`FROM python:3.13-slim-bookworm@sha256:<digest>` and let Renovate or Dependabot bump it.
Never ship `:latest`. Deeper slimming (distroless trade-offs, `dive` layer analysis) is
covered by `$docker-image-slimming`.

## Layer order for cache hits

Order instructions from least to most frequently changed: base, system packages,
dependency manifests, dependency install, source, build. Copying the whole repo before
installing dependencies invalidates the install layer on every commit.

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM deps AS build
COPY . .
RUN npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json ./
# uid 1000 is the image's "node" user; numeric so runAsNonRoot can verify it
USER 1000
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
CMD ["node", "dist/server.js"]
```

Python with uv, compiled wheels only in the builder:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM python:3.13-slim-bookworm
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 10001
CMD ["gunicorn", "app.wsgi:application", "--bind", "0.0.0.0:8000"]
```

Go to distroless:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
```

## Rules

- **System packages:** one `RUN` that updates, installs and cleans:
  `apt-get update && apt-get install -y --no-install-recommends libpq5 && rm -rf /var/lib/apt/lists/*`.
  A separate `RUN apt-get update` layer gets cached and later installs use stale indexes.
- **Secrets:** never `ARG` or `ENV` a token; both persist in image history. Use
  `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci` and build with
  `docker build --secret id=npmrc,src=$HOME/.npmrc .`.
- **User:** end with a numeric `USER` (e.g. `10001`) so Kubernetes `runAsNonRoot` can
  verify it. Create the user in the runtime stage, `--chown` copied files.
- **Signals:** use exec-form `CMD ["node", "server.js"]`. Shell form wraps the process in
  `/bin/sh -c`, which does not forward SIGTERM, so shutdown waits for the kill timeout.
  If the app spawns children or cannot reap zombies, add `tini` or run with `docker run --init`.
  Do not start Node through `npm start` in production; npm does not forward signals reliably.
- **COPY over ADD.** `ADD` auto-extracts archives and fetches URLs; use it only when you
  want exactly that.
- **Writable paths:** apps that write to `/tmp` or a cache dir need it to exist and be
  owned by the runtime user, especially if the platform sets a read-only root filesystem.
- **Build args:** `ARG` before `FROM` is only visible in `FROM` lines; redeclare it inside
  the stage to use it.
- **HEALTHCHECK** is honoured by Docker and Compose but ignored by Kubernetes, which uses
  probes. Distroless images have no shell or curl; use the app binary for the check or skip it.

## .dockerignore

Without it the whole repo, including `.git` and local `node_modules`, is sent as build
context and `COPY . .` may overwrite freshly installed dependencies.

```text
.git
**/node_modules
**/__pycache__
.venv
dist
build
coverage
.env
.env.*
!.env.example
*.log
Dockerfile*
compose*.yaml
```

## Workflow

```
- [ ] 1. Inspect app start command, lockfile, native deps, existing CI build
- [ ] 2. Run scripts/dockerfile_audit.py on the current Dockerfile (if any)
- [ ] 3. Write multi-stage Dockerfile and .dockerignore
- [ ] 4. docker build --check . (build checks, Docker 27+/Buildx 0.15+)
- [ ] 5. Build, then rebuild after touching one source file: deps layer must be CACHED
- [ ] 6. Run the container, hit the health endpoint, docker stop and time the shutdown
- [ ] 7. Inspect size, user and history; scan for CVEs if a scanner is available
```

## Verification

```bash
docker build --check .                                   # lint-style build checks
docker build -t app:dev .
touch src/index.ts && docker build -t app:dev . 2>&1 | grep -E "CACHED|npm ci"
docker run --rm -d --name app -p 3000:3000 app:dev
docker inspect --format '{{.Config.User}}' app:dev       # must not be empty or root
time docker stop app                                     # should be well under 10 s
docker image ls app:dev --format '{{.Size}}'
docker history --no-trunc app:dev | grep -iE "token|password|secret" || echo "no secrets in history"
```

Optional when installed: `hadolint Dockerfile`, `trivy image app:dev` or
`docker scout cves app:dev` (scanners download vulnerability databases, so they need network).

If `docker stop` takes the full 10 seconds, the process is not receiving SIGTERM: check
for shell-form `CMD` or a wrapper script missing `exec "$@"`.

## Audit script

`scripts/dockerfile_audit.py` is a dependency-free static check for the mistakes above
(unpinned or `latest` base, missing `USER`, shell-form `CMD`, `apt-get` without cleanup,
secrets in `ARG`/`ENV`, `COPY . .` before dependency install, `ADD` with URLs, missing
`.dockerignore`). It exits 1 when it finds errors.

```bash
python3 scripts/dockerfile_audit.py path/to/Dockerfile
```

## Output

When delivering, report:

```markdown
**Image:** app:dev, 142 MB (was 1.1 GB), runtime base node:22-bookworm-slim
**Stages:** deps -> build -> runtime; deps layer cached on source-only change (verified)
**Runs as:** uid 1000 (node); stops in 0.4 s on SIGTERM
**Checks:** docker build --check clean; audit script clean; trivy: 0 critical, 3 high in base (no fix available)
**Follow-ups:** pin base digest via Renovate; app writes to /app/uploads, needs a volume
```
