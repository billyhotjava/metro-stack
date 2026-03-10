#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'USAGE'
Platform->MLOps E2E check

Required (when PLATFORM_ACCESS_TOKEN is empty):
  PLATFORM_USERNAME
  PLATFORM_PASSWORD

Common env:
  PLATFORM_BASE_URL=http://127.0.0.1
  PLATFORM_API_BASE=${PLATFORM_BASE_URL}/api
  PLATFORM_ACCESS_TOKEN=
  CURL_INSECURE=0

Optional checks:
  CHECK_MENU=1
  CHECK_FORWARD_AUTH=1
  CHECK_GATEWAY=1
  MLOPS_TASKS_EXPECT_CODES=200,403

Example:
  PLATFORM_BASE_URL="https://bi.example.com" \
  PLATFORM_USERNAME="sysadmin" \
  PLATFORM_PASSWORD="***" \
  CURL_INSECURE=1 \
  bash services/dts-mlops/scripts/e2e-platform-mlops-check.sh
USAGE
  exit 0
fi

PLATFORM_BASE_URL="${PLATFORM_BASE_URL:-http://127.0.0.1}"
PLATFORM_API_BASE="${PLATFORM_API_BASE:-${PLATFORM_BASE_URL%/}/api}"
PLATFORM_ACCESS_TOKEN="${PLATFORM_ACCESS_TOKEN:-}"
PLATFORM_USERNAME="${PLATFORM_USERNAME:-}"
PLATFORM_PASSWORD="${PLATFORM_PASSWORD:-}"
CURL_INSECURE="${CURL_INSECURE:-0}"

CHECK_MENU="${CHECK_MENU:-1}"
CHECK_FORWARD_AUTH="${CHECK_FORWARD_AUTH:-1}"
CHECK_GATEWAY="${CHECK_GATEWAY:-1}"
MLOPS_TASKS_EXPECT_CODES="${MLOPS_TASKS_EXPECT_CODES:-200,403}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

fail() {
  local code="$1"
  local message="$2"
  echo "[e2e] FAIL[${code}] ${message}" >&2
  exit 1
}

trim_token() {
  local raw="$1"
  raw="${raw#"${raw%%[![:space:]]*}"}"
  raw="${raw%"${raw##*[![:space:]]}"}"
  if [[ "${raw}" == Bearer\ * ]]; then
    raw="${raw#Bearer }"
  fi
  echo "${raw}"
}

http_request() {
  local method="$1"
  local url="$2"
  local body="${3:-}"
  shift 3 || true
  local -a headers=("$@")

  local body_file="${TMP_DIR}/body.$RANDOM.json"
  local header_file="${TMP_DIR}/headers.$RANDOM.txt"
  local -a args=(-sS -X "${method}" "${url}" -D "${header_file}" -o "${body_file}" -w "%{http_code}")
  if [[ "${CURL_INSECURE}" == "1" ]]; then
    args=(-k "${args[@]}")
  fi
  if [[ -n "${body}" ]]; then
    args+=(-H "Content-Type: application/json" --data "${body}")
  fi
  for h in "${headers[@]}"; do
    args+=(-H "${h}")
  done

  local status
  if ! status="$(curl "${args[@]}")"; then
    fail "NETWORK" "curl failed: ${method} ${url}"
  fi
  printf "%s|%s|%s\n" "${status}" "${header_file}" "${body_file}"
}

expect_status_in() {
  local status="$1"
  local allow_csv="$2"
  local context="$3"
  local body_file="$4"
  IFS=',' read -r -a allow <<<"${allow_csv}"
  local ok=0
  for item in "${allow[@]}"; do
    if [[ "${status}" == "${item}" ]]; then
      ok=1
      break
    fi
  done
  if [[ "${ok}" != "1" ]]; then
    echo "[e2e] response body (${context}):" >&2
    cat "${body_file}" >&2 || true
    fail "HTTP_${status}" "${context}, expected in [${allow_csv}]"
  fi
  echo "[e2e] PASS ${context}: ${status}"
}

json_pick_first() {
  local file="$1"
  shift
  python3 - "$file" "$@" <<'PY'
import json
import sys
from typing import Any

path = sys.argv[1]
candidates = sys.argv[2:]
with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

def pick(obj: Any, key_path: str):
    cur = obj
    for token in key_path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(token)
        else:
            return None
    return cur

for key in candidates:
    v = pick(data, key)
    if isinstance(v, str) and v.strip():
        print(v.strip())
        sys.exit(0)
print("")
PY
}

check_menu_has_mlops() {
  local file="$1"
  python3 - "$file" <<'PY'
import json
import sys
from typing import Any

path = sys.argv[1]
with open(path, "r", encoding="utf-8") as f:
    payload = json.load(f)

root = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
hits: list[tuple[str, str]] = []
keys = {"path", "component", "externalLink", "external_link", "route", "url", "href"}

def walk(node: Any):
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str):
                txt = v.strip()
                if txt.startswith("/mlops"):
                    if k in keys:
                        hits.append((k, txt))
            walk(v)
    elif isinstance(node, list):
        for item in node:
            walk(item)

walk(root)
if not hits:
    print("0")
    sys.exit(2)
print(str(len(hits)))
print(f"{hits[0][0]}={hits[0][1]}")
PY
}

has_header() {
  local header_file="$1"
  local name="$2"
  if grep -qi "^${name}:" "${header_file}"; then
    return 0
  fi
  return 1
}

AUTH_TOKEN="$(trim_token "${PLATFORM_ACCESS_TOKEN}")"
if [[ -z "${AUTH_TOKEN}" ]]; then
  if [[ -z "${PLATFORM_USERNAME}" || -z "${PLATFORM_PASSWORD}" ]]; then
    fail "MISSING_LOGIN" "set PLATFORM_ACCESS_TOKEN or PLATFORM_USERNAME/PLATFORM_PASSWORD"
  fi
  LOGIN_BODY="$(python3 - "${PLATFORM_USERNAME}" "${PLATFORM_PASSWORD}" <<'PY'
import json
import sys
print(json.dumps({"username": sys.argv[1], "password": sys.argv[2]}, ensure_ascii=False))
PY
)"
  echo "[e2e] login via ${PLATFORM_API_BASE}/keycloak/auth/login"
  IFS='|' read -r status _hdr body_file < <(
    http_request "POST" "${PLATFORM_API_BASE%/}/keycloak/auth/login" \
      "${LOGIN_BODY}" \
      "Accept: application/json"
  )
  expect_status_in "${status}" "200" "platform login" "${body_file}"
  AUTH_TOKEN="$(json_pick_first "${body_file}" "data.accessToken" "accessToken")"
  if [[ -z "${AUTH_TOKEN}" ]]; then
    echo "[e2e] login response body:" >&2
    cat "${body_file}" >&2 || true
    fail "LOGIN_PARSE" "cannot parse accessToken"
  fi
fi

echo "[e2e] PLATFORM_BASE_URL=${PLATFORM_BASE_URL%/}"
echo "[e2e] PLATFORM_API_BASE=${PLATFORM_API_BASE%/}"
echo "[e2e] CHECK_MENU=${CHECK_MENU} CHECK_FORWARD_AUTH=${CHECK_FORWARD_AUTH} CHECK_GATEWAY=${CHECK_GATEWAY}"

AUTH_HEADER="Authorization: Bearer ${AUTH_TOKEN}"

if [[ "${CHECK_MENU}" == "1" ]]; then
  IFS='|' read -r status _hdr body_file < <(
    http_request "GET" "${PLATFORM_API_BASE%/}/menu/tree" "" \
      "${AUTH_HEADER}" \
      "Accept: application/json"
  )
  expect_status_in "${status}" "200" "GET /api/menu/tree" "${body_file}"
  if ! menu_out="$(check_menu_has_mlops "${body_file}")"; then
    echo "[e2e] menu/tree body:" >&2
    cat "${body_file}" >&2 || true
    fail "MENU_MISSING_MLOPS" "menu tree does not include /mlops entry"
  fi
  echo "[e2e] PASS menu includes /mlops: ${menu_out//$'\n'/, }"
fi

if [[ "${CHECK_FORWARD_AUTH}" == "1" ]]; then
  IFS='|' read -r status hdr_file body_file < <(
    http_request "GET" "${PLATFORM_API_BASE%/}/forward-auth" "" \
      "${AUTH_HEADER}" \
      "X-Forwarded-Uri: /mlops" \
      "X-Forwarded-Prefix: /mlops"
  )
  expect_status_in "${status}" "204" "GET /api/forward-auth (ui)" "${body_file}"
  if ! has_header "${hdr_file}" "X-DTS-User"; then
    fail "FORWARD_AUTH_HEADERS" "missing X-DTS-User in forward-auth response (ui)"
  fi

  IFS='|' read -r status hdr_file body_file < <(
    http_request "GET" "${PLATFORM_API_BASE%/}/forward-auth" "" \
      "${AUTH_HEADER}" \
      "X-Forwarded-Uri: /mlops/api/health" \
      "X-Forwarded-Prefix: /mlops"
  )
  expect_status_in "${status}" "204" "GET /api/forward-auth (api)" "${body_file}"
  if ! has_header "${hdr_file}" "X-DTS-User"; then
    fail "FORWARD_AUTH_HEADERS" "missing X-DTS-User in forward-auth response (api)"
  fi
fi

if [[ "${CHECK_GATEWAY}" == "1" ]]; then
  IFS='|' read -r status _hdr body_file < <(
    http_request "GET" "${PLATFORM_BASE_URL%/}/mlops/" "" \
      "${AUTH_HEADER}"
  )
  expect_status_in "${status}" "200" "GET /mlops/" "${body_file}"

  IFS='|' read -r status _hdr body_file < <(
    http_request "GET" "${PLATFORM_BASE_URL%/}/mlops/api/health" "" \
      "${AUTH_HEADER}" \
      "Accept: application/json"
  )
  expect_status_in "${status}" "200" "GET /mlops/api/health" "${body_file}"

  IFS='|' read -r status _hdr body_file < <(
    http_request "GET" "${PLATFORM_BASE_URL%/}/mlops/api/tasks" "" \
      "${AUTH_HEADER}" \
      "Accept: application/json"
  )
  expect_status_in "${status}" "${MLOPS_TASKS_EXPECT_CODES}" "GET /mlops/api/tasks" "${body_file}"
  if [[ "${status}" == "403" ]]; then
    echo "[e2e] NOTE /mlops/api/tasks is 403: token has no mlops read permission"
  fi
fi

echo "[e2e] all platform->mlops checks passed"
