# Dockerfile patterns

All examples assume BuildKit (default in current Docker). Start each Dockerfile with
`# syntax=docker/dockerfile:1` so the latest stable frontend features (cache, secret and
bind mounts) are available. Pin base images by digest in the final version; tags are
shown here for readability. Distroless tags below use `debian12`; use the newest
`debianNN` variant listed in the distroless README if one exists for your runtime.

## Base image choice

| Final base | Has shell/package manager | Typical use | Notes |
|---|---|---|---|
| `scratch` | No | Fully static binaries (Go with `CGO_ENABLED=0`, Rust musl) | Add CA certs and tzdata yourself if needed |
| `gcr.io/distroless/static-debian12:nonroot` | No | Static binaries | Includes CA certs, tzdata, `/etc/passwd` with `nonroot` (65532) |
| `gcr.io/distroless/base-debian12` / `cc-debian12` | No | Dynamically linked binaries (glibc; `cc` adds libgcc/libstdc++) | |
| `gcr.io/distroless/nodejs22-debian12` | No | Node apps | Entrypoint is `node`; `CMD ["dist/server.js"]` |
| `gcr.io/distroless/python3-debian12` | No | Python apps | Ships the Debian Python version; match your build stage |
| `gcr.io/distroless/java21-debian12` | No | JVM apps | |
| `cgr.dev/chainguard/<runtime>` | No (non `-dev` tags) | Minimal images rebuilt frequently | Free tier offers limited tags; check what versions are available |
| `<runtime>:<ver>-slim` (Debian) | Yes | When you need a shell, init scripts, or OS packages at runtime | Remove build tools; run as non-root |

`:debug` variants of distroless add a busybox shell for troubleshooting; do not ship them
to production.

## Node.js

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY . .
RUN npm run build

FROM gcr.io/distroless/nodejs22-debian12:nonroot
WORKDIR /app
ENV NODE_ENV=production
COPY --from=deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY package.json ./
EXPOSE 8080
CMD ["dist/server.js"]
```

pnpm: `RUN --mount=type=cache,id=pnpm,target=/pnpm/store pnpm install --frozen-lockfile`
with `corepack enable` in the build stage and `pnpm deploy --prod /out` (or `pnpm prune
--prod`) to produce a production-only tree. Private registry token:
`RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci` and build with
`docker buildx build --secret id=npmrc,src=$HOME/.npmrc .`.

Native modules (`sharp`, `bcrypt`, `better-sqlite3`) must be built in a stage with the
same libc as the final base: Debian build stage for distroless Debian images.

## Python (uv)

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.11-slim-bookworm AS build
# pin uv to the version the project uses
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# distroless python3-debian12 ships Debian 12's Python 3.11: build stage must match
FROM gcr.io/distroless/python3-debian12:nonroot
WORKDIR /app
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000
ENTRYPOINT ["/app/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

The venv's interpreter symlink points at the build stage's Python path
(`/usr/local/bin/python3` in the official image vs `/usr/bin/python3` in distroless). If
the venv fails to start, either use `python:3.x-slim` as the final base too, or create the
venv with the same interpreter path, or install into a target directory with
`uv pip install --target` and set `PYTHONPATH`. Test it; do not assume.

pip instead of uv: `RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt`
(no `--no-cache-dir` needed with a cache mount; the cache is not in the layer).

## Go

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/app /app
USER nonroot:nonroot
ENTRYPOINT ["/app"]
```

Multi-arch builds: use `--platform=$BUILDPLATFORM` on the build stage and set
`GOOS=$TARGETOS GOARCH=$TARGETARCH` (declare `ARG TARGETOS TARGETARCH`) to cross-compile
instead of emulating.

## Java (Gradle)

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY gradlew settings.gradle* build.gradle* ./
COPY gradle ./gradle
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon dependencies > /dev/null
COPY . .
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon bootJar -x test

FROM gcr.io/distroless/java21-debian12:nonroot
WORKDIR /app
COPY --from=build /src/build/libs/*.jar /app/app.jar
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
```

Spring Boot layered jars (`java -Djarmode=tools -jar app.jar extract --layers`) split
dependencies from application classes so code changes push a small layer.

## Debian slim final stage with non-root user

```dockerfile
FROM python:3.13-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpq5 \
 && rm -rf /var/lib/apt/lists/*
RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid app --no-create-home app
WORKDIR /app
COPY --from=build --chown=app:app /app /app
USER 10001:10001
```

Numeric `USER` lets Kubernetes `runAsNonRoot` verify the user without reading
`/etc/passwd`.

## .dockerignore starter

```
.git
.github
**/node_modules
**/__pycache__
**/.venv
dist
build
coverage
.env
.env.*
*.pem
Dockerfile*
docker-compose*.yml
```

Keep files the build needs (for example, if the build reads `Dockerfile` or `.env.example`,
remove those lines).

## Layer hygiene

- One `RUN` for `apt-get update && apt-get install ... && rm -rf /var/lib/apt/lists/*`.
- Files deleted in a later layer still count in earlier layers; delete in the same `RUN`
  or, better, never copy them into the final stage.
- `COPY --link` (with the dockerfile:1 syntax) makes copied layers independent of earlier
  layers, which improves cache reuse when the base changes.
- Exec-form `CMD ["bin", "arg"]` so the process is PID 1 and receives signals; add
  `--init` / `tini` if the app does not reap children.
