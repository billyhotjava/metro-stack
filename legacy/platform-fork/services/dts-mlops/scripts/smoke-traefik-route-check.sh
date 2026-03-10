#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'USAGE'
Smoke-check Traefik route for dts-mlops by mounting a temporary container with labels.

Env vars:
  MLOPS_IMAGE=dts-mlops:local
  ROUTE_HOST=bi.example.com
  ROUTE_PREFIX=/mlops
  AUTH_ROUTE_PREFIX=/mlops-sec
  TRAEFIK_NETWORK=dts-core
  RESOLVE_IP=127.0.0.1
  HTTPS_PORT=443
  CURL_INSECURE=1
  STARTUP_WAIT_SECONDS=30
  CHECK_AUTH_MIDDLEWARE=1
  AUTH_MIDDLEWARE=platform-forward-auth@file

Example:
  MLOPS_IMAGE=dts-mlops:merge-check-cpu \
  ROUTE_HOST=bi.iae.caep \
  bash services/dts-mlops/scripts/smoke-traefik-route-check.sh
USAGE
  exit 0
fi

MLOPS_IMAGE="${MLOPS_IMAGE:-dts-mlops:local}"
ROUTE_HOST="${ROUTE_HOST:-bi.iae.caep}"
ROUTE_PREFIX="${ROUTE_PREFIX:-/mlops}"
AUTH_ROUTE_PREFIX="${AUTH_ROUTE_PREFIX:-/mlops-sec}"
TRAEFIK_NETWORK="${TRAEFIK_NETWORK:-dts-core}"
RESOLVE_IP="${RESOLVE_IP:-127.0.0.1}"
HTTPS_PORT="${HTTPS_PORT:-443}"
CURL_INSECURE="${CURL_INSECURE:-1}"
STARTUP_WAIT_SECONDS="${STARTUP_WAIT_SECONDS:-30}"
CHECK_AUTH_MIDDLEWARE="${CHECK_AUTH_MIDDLEWARE:-1}"
AUTH_MIDDLEWARE="${AUTH_MIDDLEWARE:-platform-forward-auth@file}"

if ! command -v docker >/dev/null 2>&1; then
  echo "[route-check] ERROR: docker not found" >&2
  exit 2
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "[route-check] ERROR: curl not found" >&2
  exit 2
fi

created_containers=()
cleanup() {
  if [[ "${#created_containers[@]}" -gt 0 ]]; then
    docker rm -f "${created_containers[@]}" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

curl_request() {
  local url="$1"
  local body_file="$2"
  local -a args=(-sS -o "${body_file}" -w "%{http_code}" --resolve "${ROUTE_HOST}:${HTTPS_PORT}:${RESOLVE_IP}")
  if [[ "${CURL_INSECURE}" == "1" ]]; then
    args=(-k "${args[@]}")
  fi
  curl "${args[@]}" "${url}"
}

wait_for_codes() {
  local url="$1"
  local allowed_csv="$2"
  local body_file="$3"
  local timeout_sec="$4"
  local begin
  begin="$(date +%s)"
  while true; do
    local code
    code="$(curl_request "${url}" "${body_file}" || true)"
    IFS=',' read -r -a allowed <<<"${allowed_csv}"
    local ok="0"
    local candidate
    for candidate in "${allowed[@]}"; do
      if [[ "${code}" == "${candidate}" ]]; then
        ok="1"
        break
      fi
    done
    if [[ "${ok}" == "1" ]]; then
      echo "${code}"
      return 0
    fi
    if (( "$(date +%s)" - begin >= timeout_sec )); then
      echo "${code}"
      return 1
    fi
    sleep 1
  done
}

start_temp_route() {
  local suffix="$1"
  local path_prefix="$2"
  local extra_middlewares="$3"
  local cname="dts-mlops-route-check-${suffix}-$$"
  local strip="dts-strip-mlops-api-check-${suffix}-$$"
  local router="dts-mlops-api-check-${suffix}-$$"
  local service="dts-mlops-api-check-${suffix}-$$"
  local middlewares="${strip}@docker"
  if [[ -n "${extra_middlewares}" ]]; then
    middlewares="${extra_middlewares},${middlewares}"
  fi

  docker run -d --name "${cname}" --network "${TRAEFIK_NETWORK}" \
    -l traefik.enable=true \
    -l "traefik.docker.network=${TRAEFIK_NETWORK}" \
    -l "traefik.http.middlewares.${strip}.stripprefix.prefixes=${path_prefix}" \
    -l "traefik.http.routers.${router}.rule=Host(\`${ROUTE_HOST}\`) && PathPrefix(\`${path_prefix}/api\`)" \
    -l "traefik.http.routers.${router}.entrypoints=websecure" \
    -l "traefik.http.routers.${router}.tls=true" \
    -l "traefik.http.routers.${router}.priority=239" \
    -l "traefik.http.services.${service}.loadbalancer.server.port=8080" \
    -l "traefik.http.routers.${router}.middlewares=${middlewares}" \
    "${MLOPS_IMAGE}" >/dev/null

  created_containers+=("${cname}")
}

tmp_dir="$(mktemp -d)"
trap 'rm -rf "${tmp_dir}"; cleanup' EXIT

echo "[route-check] image=${MLOPS_IMAGE}"
echo "[route-check] host=${ROUTE_HOST}, resolve=${RESOLVE_IP}:${HTTPS_PORT}, network=${TRAEFIK_NETWORK}"

start_temp_route "open" "${ROUTE_PREFIX}" ""
open_body="${tmp_dir}/open-health.json"
open_url="https://${ROUTE_HOST}${ROUTE_PREFIX}/api/health"
open_code="$(wait_for_codes "${open_url}" "200" "${open_body}" "${STARTUP_WAIT_SECONDS}")" || {
  echo "[route-check] FAIL open route ${open_url}, http=${open_code}" >&2
  cat "${open_body}" >&2 || true
  exit 1
}
if ! grep -q '"service":"dts-mlops"' "${open_body}"; then
  echo "[route-check] FAIL open route body mismatch" >&2
  cat "${open_body}" >&2 || true
  exit 1
fi
echo "[route-check] PASS open route ${open_url} -> ${open_code}"

if [[ "${CHECK_AUTH_MIDDLEWARE}" == "1" ]]; then
  start_temp_route "auth" "${AUTH_ROUTE_PREFIX}" "${AUTH_MIDDLEWARE}"
  auth_body="${tmp_dir}/auth-health.json"
  auth_url="https://${ROUTE_HOST}${AUTH_ROUTE_PREFIX}/api/health"
  auth_code="$(wait_for_codes "${auth_url}" "401,403,302,303" "${auth_body}" "${STARTUP_WAIT_SECONDS}")" || {
    echo "[route-check] FAIL auth route ${auth_url}, http=${auth_code}" >&2
    cat "${auth_body}" >&2 || true
    exit 1
  }
  echo "[route-check] PASS auth middleware route ${auth_url} -> ${auth_code}"
fi

echo "[route-check] all checks passed"
