#!/usr/bin/env bash
set -euo pipefail

# Smoke test for dts-mlops API.
# Works for:
# 1) direct API (default): http://127.0.0.1:8080/api
# 2) gateway path: https://bi.example.com/mlops/api

API_BASE="${MLOPS_API_BASE:-http://127.0.0.1:8080/api}"
TASK_ID="${MLOPS_TASK_ID:-P0-01}"
CHECK_AUTH="${MLOPS_CHECK_AUTH:-1}"
INCLUDE_TRUSTED_HEADERS="${MLOPS_INCLUDE_TRUSTED_HEADERS:-1}"

MLOPS_USER="${MLOPS_USER:-mlops-smoke}"
MLOPS_VIEW_PERMS="${MLOPS_VIEW_PERMS:-mlops.metro.view}"
MLOPS_EXEC_PERMS="${MLOPS_EXEC_PERMS:-mlops.metro.ops}"
MLOPS_CANCEL_PERMS="${MLOPS_CANCEL_PERMS:-mlops.metro.admin}"

AUTH_BEARER="${MLOPS_AUTH_BEARER:-}"
AUTH_COOKIE="${MLOPS_AUTH_COOKIE:-}"

if ! command -v curl >/dev/null 2>&1; then
  echo "[smoke] curl is required" >&2
  exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "[smoke] python3 is required" >&2
  exit 2
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

add_common_headers() {
  local target_name="$1"
  local -n out_ref="${target_name}"
  out_ref+=(-H "Accept: application/json")
  if [[ -n "${AUTH_BEARER}" ]]; then
    out_ref+=(-H "Authorization: Bearer ${AUTH_BEARER}")
  fi
  if [[ -n "${AUTH_COOKIE}" ]]; then
    out_ref+=(-H "Cookie: ${AUTH_COOKIE}")
  fi
}

build_view_headers() {
  local target_name="$1"
  local -n out_ref="${target_name}"
  add_common_headers "${target_name}"
  if [[ "${INCLUDE_TRUSTED_HEADERS}" == "1" ]]; then
    out_ref+=(
      -H "X-DTS-User: ${MLOPS_USER}"
      -H "X-DTS-Permissions: ${MLOPS_VIEW_PERMS}"
      -H "X-DTS-Roles: ROLE_OP_ADMIN"
    )
  fi
}

build_exec_headers() {
  local target_name="$1"
  local -n out_ref="${target_name}"
  add_common_headers "${target_name}"
  if [[ "${INCLUDE_TRUSTED_HEADERS}" == "1" ]]; then
    out_ref+=(
      -H "X-DTS-User: ${MLOPS_USER}"
      -H "X-DTS-Permissions: ${MLOPS_EXEC_PERMS}"
      -H "X-DTS-Roles: ROLE_OP_ADMIN"
    )
  fi
}

build_cancel_headers() {
  local target_name="$1"
  local -n out_ref="${target_name}"
  add_common_headers "${target_name}"
  if [[ "${INCLUDE_TRUSTED_HEADERS}" == "1" ]]; then
    out_ref+=(
      -H "X-DTS-User: ${MLOPS_USER}"
      -H "X-DTS-Permissions: ${MLOPS_CANCEL_PERMS}"
      -H "X-DTS-Roles: ROLE_OP_ADMIN"
    )
  fi
}

request_json() {
  local method="$1"
  local path="$2"
  local body="${3:-}"
  shift 3 || true
  local -a extra_headers=("$@")
  local output="${TMP_DIR}/resp.json"
  local -a curl_args=(
    -sS
    -o "${output}"
    -w "%{http_code}"
    -X "${method}"
    "${API_BASE}${path}"
  )
  if [[ -n "${body}" ]]; then
    curl_args+=(-H "Content-Type: application/json" --data "${body}")
  fi
  curl_args+=("${extra_headers[@]}")
  local code
  code="$(curl "${curl_args[@]}")"
  printf "%s|%s\n" "${code}" "${output}"
}

expect_status() {
  local actual="$1"
  local expected="$2"
  local context="$3"
  local body_file="$4"
  if [[ "${actual}" != "${expected}" ]]; then
    echo "[smoke] FAIL ${context}: expected=${expected}, actual=${actual}" >&2
    echo "[smoke] response body:" >&2
    cat "${body_file}" >&2 || true
    exit 1
  fi
  echo "[smoke] PASS ${context}: ${actual}"
}

extract_json_field() {
  local file="$1"
  local key="$2"
  python3 - "$file" "$key" <<'PY'
import json, sys
path, key = sys.argv[1], sys.argv[2]
with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)
value = data
for token in key.split("."):
    if isinstance(value, dict):
        value = value.get(token)
    else:
        value = None
        break
if value is None:
    print("")
else:
    print(value)
PY
}

echo "[smoke] API_BASE=${API_BASE}"
echo "[smoke] TASK_ID=${TASK_ID}"
echo "[smoke] INCLUDE_TRUSTED_HEADERS=${INCLUDE_TRUSTED_HEADERS}"

IFS='|' read -r code file < <(request_json "GET" "/health" "")
expect_status "${code}" "200" "GET /health" "${file}"

if [[ "${CHECK_AUTH}" == "1" ]]; then
  IFS='|' read -r code file < <(request_json "GET" "/tasks" "")
  if [[ "${code}" != "401" && "${code}" != "403" ]]; then
    echo "[smoke] FAIL GET /tasks without auth: expected 401/403, actual=${code}" >&2
    cat "${file}" >&2 || true
    exit 1
  fi
  echo "[smoke] PASS GET /tasks without auth: ${code}"
fi

view_headers=()
build_view_headers view_headers
IFS='|' read -r code file < <(request_json "GET" "/tasks" "" "${view_headers[@]}")
expect_status "${code}" "200" "GET /tasks (view)" "${file}"

exec_headers=()
build_exec_headers exec_headers
IFS='|' read -r code file < <(request_json "POST" "/tasks/${TASK_ID}/runs" '{"args":[],"env":{},"dry_run":true}' "${exec_headers[@]}")
expect_status "${code}" "201" "POST /tasks/${TASK_ID}/runs dry_run" "${file}"
RUN_ID="$(extract_json_field "${file}" "run_id")"
if [[ -z "${RUN_ID}" ]]; then
  echo "[smoke] FAIL cannot parse run_id" >&2
  cat "${file}" >&2 || true
  exit 1
fi
echo "[smoke] run_id=${RUN_ID}"

IFS='|' read -r code file < <(request_json "GET" "/runs/${RUN_ID}/log?lines=60" "" "${view_headers[@]}")
expect_status "${code}" "200" "GET /runs/${RUN_ID}/log" "${file}"

IFS='|' read -r code file < <(request_json "GET" "/runs/${RUN_ID}/artifacts?limit=50" "" "${view_headers[@]}")
expect_status "${code}" "200" "GET /runs/${RUN_ID}/artifacts" "${file}"

cancel_headers=()
build_cancel_headers cancel_headers
IFS='|' read -r code file < <(request_json "POST" "/runs/${RUN_ID}/cancel" "" "${cancel_headers[@]}")
expect_status "${code}" "200" "POST /runs/${RUN_ID}/cancel" "${file}"

IFS='|' read -r code file < <(request_json "POST" "/stages/P0/runs" '{"args":[],"env":{},"dry_run":true}' "${exec_headers[@]}")
expect_status "${code}" "201" "POST /stages/P0/runs dry_run" "${file}"

echo "[smoke] all checks passed"
