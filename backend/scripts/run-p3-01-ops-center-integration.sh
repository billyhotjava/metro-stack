#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
REGISTRY_FILE="${1:-}"
EVENTS_CSV="${2:-}"
STREAM_SUMMARY="${3:-}"
AUTO_DEMO_ACTIONS="${AUTO_DEMO_ACTIONS:-1}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-01/${TS}"
STATE_FILE="${OUT_DIR}/ops-center-state.json"

if [[ -z "${REGISTRY_FILE}" ]]; then
  REGISTRY_FILE="$(ls -1dt "${ARTIFACT_ROOT}"/p1-03/*/model-registry.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${EVENTS_CSV}" ]]; then
  EVENTS_CSV="$(ls -1dt "${ARTIFACT_ROOT}"/p2-01/*/selected-alert-events.csv 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p1-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${REGISTRY_FILE}" || ! -f "${REGISTRY_FILE}" ]]; then
  echo "ERROR: registry file not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${EVENTS_CSV}" || ! -f "${EVENTS_CSV}" ]]; then
  echo "ERROR: events csv not found. pass as second arg." >&2
  exit 3
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.integration.ops_center
  --registry-file "${REGISTRY_FILE}"
  --events-csv "${EVENTS_CSV}"
  --output-dir "${OUT_DIR}"
  --state-file "${STATE_FILE}"
)

if [[ -n "${STREAM_SUMMARY}" && -f "${STREAM_SUMMARY}" ]]; then
  CMD+=(--stream-summary "${STREAM_SUMMARY}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run-initial.log"
cp "${OUT_DIR}/ops-center-dashboard.json" "${OUT_DIR}/ops-center-dashboard-initial.json"

if [[ "${AUTO_DEMO_ACTIONS}" == "1" ]]; then
  read -r DEMO_EVENT_ID < <("${VENV_DIR}/bin/python" - "${OUT_DIR}/ops-center-dashboard.json" <<'PY'
import json
import sys
from pathlib import Path
dash = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
events = dash.get("events", [])
if not events:
    print(0)
    raise SystemExit
high = [e for e in events if e.get("severity") == "high"]
target = high[0]["event_id"] if high else events[0]["event_id"]
print(target)
PY
)

  if [[ "${DEMO_EVENT_ID}" != "0" ]]; then
    CMD_ACTION=(
      "${VENV_DIR}/bin/python" -m metro_mlops.integration.ops_center
      --registry-file "${REGISTRY_FILE}"
      --events-csv "${EVENTS_CSV}"
      --output-dir "${OUT_DIR}"
      --state-file "${STATE_FILE}"
      --confirm-event-id "${DEMO_EVENT_ID}"
      --ticket-event-id "${DEMO_EVENT_ID}"
    )
    if [[ -n "${STREAM_SUMMARY}" && -f "${STREAM_SUMMARY}" ]]; then
      CMD_ACTION+=(--stream-summary "${STREAM_SUMMARY}")
    fi
    "${CMD_ACTION[@]}" | tee "${OUT_DIR}/run-action.log"
    cp "${OUT_DIR}/ops-center-dashboard.json" "${OUT_DIR}/ops-center-dashboard-final.json"
  fi
fi

echo "Saved p3-01 artifacts in: ${OUT_DIR}"

