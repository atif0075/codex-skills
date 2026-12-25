#!/usr/bin/env bash
# Measure a container image: cold build time, warm rebuild time, size, layer count,
# configured user, and CVE counts by severity (Trivy or Grype). Emits a markdown row.
#
# Usage:
#   image_metrics.sh [--dry-run] [--label NAME] [--context DIR --dockerfile FILE] \
#                    --tag IMAGE[:TAG] [--scanner trivy|grype|none] [--platform P] [--out FILE]
#
#   With --context/--dockerfile the image is built twice: cold (--no-cache) and warm
#   (identical rebuild). Without them, an existing local image (--tag) is measured only.
#
# Requires: docker with buildx; python3 (for JSON parsing); trivy or grype if scanning.
# Side effects: builds and loads a local image under --tag; writes scan JSON next to --out.
# Never pushes. --dry-run prints commands without running them.
# Exit codes: 0 ok; 2 usage error or missing tool; 3 build failed; 4 scan failed.
set -euo pipefail

DRY=0; LABEL=""; CONTEXT=""; DOCKERFILE=""; TAG=""; SCANNER="trivy"; PLATFORM=""; OUT=""

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --label) LABEL="$2"; shift 2 ;;
    --context) CONTEXT="$2"; shift 2 ;;
    --dockerfile) DOCKERFILE="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --scanner) SCANNER="$2"; shift 2 ;;
    --platform) PLATFORM="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$TAG" ]] || { echo "error: --tag is required" >&2; exit 2; }
[[ -z "$CONTEXT" || -n "$DOCKERFILE" ]] || DOCKERFILE="$CONTEXT/Dockerfile"
[[ -n "$LABEL" ]] || LABEL="$TAG"
case "$SCANNER" in trivy|grype|none) ;; *) echo "error: --scanner must be trivy, grype or none" >&2; exit 2 ;; esac

run() {
  if [[ $DRY -eq 1 ]]; then printf '+ %s\n' "$*"; else "$@"; fi
}

need() { command -v "$1" >/dev/null 2>&1 || { echo "error: $1 not found in PATH" >&2; exit 2; }; }
if [[ $DRY -eq 0 ]]; then
  need docker; need python3
  [[ "$SCANNER" == "none" ]] || need "$SCANNER"
  docker buildx version >/dev/null 2>&1 || { echo "error: docker buildx not available" >&2; exit 2; }
fi

now() { python3 -c 'import time; print(time.time())'; }
elapsed() { python3 -c "import sys; print(f'{float(sys.argv[2]) - float(sys.argv[1]):.1f}')" "$1" "$2"; }

COLD="n/a"; WARM="n/a"
if [[ -n "$CONTEXT" ]]; then
  PLAT_ARGS=()
  [[ -n "$PLATFORM" ]] && PLAT_ARGS=(--platform "$PLATFORM")
  BUILD=(docker buildx build "${PLAT_ARGS[@]+"${PLAT_ARGS[@]}"}" --load -f "$DOCKERFILE" -t "$TAG" "$CONTEXT")
  if [[ $DRY -eq 1 ]]; then
    run docker buildx build "${PLAT_ARGS[@]+"${PLAT_ARGS[@]}"}" --no-cache --load -f "$DOCKERFILE" -t "$TAG" "$CONTEXT"
    run "${BUILD[@]}"
  else
    t0=$(now)
    docker buildx build "${PLAT_ARGS[@]+"${PLAT_ARGS[@]}"}" --no-cache --load -f "$DOCKERFILE" -t "$TAG" "$CONTEXT" \
      >/dev/null 2>"${TMPDIR:-/tmp}/image_metrics_build.log" || { echo "error: cold build failed; see ${TMPDIR:-/tmp}/image_metrics_build.log" >&2; exit 3; }
    t1=$(now); COLD=$(elapsed "$t0" "$t1")
    "${BUILD[@]}" >/dev/null 2>>"${TMPDIR:-/tmp}/image_metrics_build.log" || { echo "error: warm build failed" >&2; exit 3; }
    t2=$(now); WARM=$(elapsed "$t1" "$t2")
  fi
fi

if [[ $DRY -eq 1 ]]; then
  run docker image inspect -f '{{.Size}} {{len .RootFS.Layers}} {{.Config.User}}' "$TAG"
  [[ "$SCANNER" == "trivy" ]] && run trivy image --quiet --format json --output "<scan.json>" "$TAG"
  [[ "$SCANNER" == "grype" ]] && run grype "$TAG" -o json
  exit 0
fi

docker image inspect "$TAG" >/dev/null 2>&1 || { echo "error: image $TAG not found locally" >&2; exit 2; }
read -r SIZE LAYERS USERCFG < <(docker image inspect -f '{{.Size}} {{len .RootFS.Layers}} {{if .Config.User}}{{.Config.User}}{{else}}(root){{end}}' "$TAG")
SIZE_MB=$(python3 -c "import sys; print(f'{int(sys.argv[1]) / 1e6:.1f}')" "$SIZE")

CVES="not scanned"; SCAN_FILE=""
if [[ "$SCANNER" != "none" ]]; then
  base="${OUT%.md}"; [[ -n "$OUT" ]] || base="${TMPDIR:-/tmp}/image_metrics"
  SCAN_FILE="${base}-${SCANNER}.json"
  if [[ "$SCANNER" == "trivy" ]]; then
    trivy image --quiet --format json --output "$SCAN_FILE" "$TAG" || { echo "error: trivy failed" >&2; exit 4; }
  else
    grype "$TAG" -o json > "$SCAN_FILE" || { echo "error: grype failed" >&2; exit 4; }
  fi
  CVES=$(python3 - "$SCAN_FILE" "$SCANNER" <<'PY'
import json, sys, collections
path, scanner = sys.argv[1], sys.argv[2]
d = json.load(open(path))
c = collections.Counter()
if scanner == "trivy":
    for r in d.get("Results", []) or []:
        for v in r.get("Vulnerabilities") or []:
            c[(v.get("Severity", "UNKNOWN").upper(), bool(v.get("FixedVersion")))] += 1
else:
    for m in d.get("matches", []) or []:
        v = m.get("vulnerability", {})
        fixed = (v.get("fix") or {}).get("state") == "fixed"
        c[(v.get("severity", "Unknown").upper(), fixed)] += 1
def n(sev, fixed=None):
    return sum(k for (s, f), k in c.items() if s == sev and (fixed is None or f == fixed))
print(f"C {n('CRITICAL')} ({n('CRITICAL', True)} fixed) / H {n('HIGH')} ({n('HIGH', True)} fixed) / "
      f"M {n('MEDIUM')} / L {n('LOW')}")
PY
)
fi

HEADER="| label | image | size MB | layers | user | cold build s | warm rebuild s | CVEs (critical/high/medium/low) |"
SEP="|---|---|---:|---:|---|---:|---:|---|"
ROW="| $LABEL | $TAG | $SIZE_MB | $LAYERS | $USERCFG | $COLD | $WARM | $CVES |"
printf '%s\n%s\n%s\n' "$HEADER" "$SEP" "$ROW"
if [[ -n "$OUT" ]]; then
  {
    printf '%s\n%s\n%s\n' "$HEADER" "$SEP" "$ROW"
    printf '\nMeasured %s on %s; docker %s' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(uname -sm)" "$(docker version -f '{{.Server.Version}}' 2>/dev/null || echo '?')"
    [[ -n "$SCAN_FILE" ]] && printf '; scan JSON %s; %s' "$SCAN_FILE" "$($SCANNER --version 2>/dev/null | head -1)"
    printf '\n'
  } > "$OUT"
fi
