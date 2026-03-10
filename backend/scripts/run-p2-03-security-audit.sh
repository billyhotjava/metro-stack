#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATASET_DIR="${1:-}"
REGISTRY_FILE="${2:-}"
ORCHESTRATION_EVENTS="${3:-}"
THRESHOLD_STRATEGY="${4:-}"
REPLAY_SUMMARY="${5:-}"
REPORT_MONTH="${REPORT_MONTH:-$(date +%Y-%m)}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-03/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${REGISTRY_FILE}" ]]; then
  REGISTRY_FILE="$(ls -1dt "${ARTIFACT_ROOT}"/p1-03/*/model-registry.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${ORCHESTRATION_EVENTS}" ]]; then
  ORCHESTRATION_EVENTS="$(ls -1dt "${ARTIFACT_ROOT}"/p1-04/*/task-events.jsonl 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${THRESHOLD_STRATEGY}" ]]; then
  THRESHOLD_STRATEGY="$(ls -1dt "${ARTIFACT_ROOT}"/p2-01/*/selected-strategy.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${REPLAY_SUMMARY}" ]]; then
  REPLAY_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p2-02/*/replay-idempotency-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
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
  "${VENV_DIR}/bin/python" -m metro_mlops.security.audit_closure
  --dataset-dir "${DATASET_DIR}"
  --output-dir "${OUT_DIR}"
  --report-month "${REPORT_MONTH}"
)

if [[ -n "${REGISTRY_FILE}" && -f "${REGISTRY_FILE}" ]]; then
  CMD+=(--registry-file "${REGISTRY_FILE}")
fi
if [[ -n "${ORCHESTRATION_EVENTS}" && -f "${ORCHESTRATION_EVENTS}" ]]; then
  CMD+=(--orchestration-events "${ORCHESTRATION_EVENTS}")
fi
if [[ -n "${THRESHOLD_STRATEGY}" && -f "${THRESHOLD_STRATEGY}" ]]; then
  CMD+=(--threshold-strategy "${THRESHOLD_STRATEGY}")
fi
if [[ -n "${REPLAY_SUMMARY}" && -f "${REPLAY_SUMMARY}" ]]; then
  CMD+=(--replay-summary "${REPLAY_SUMMARY}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved p2-03 artifacts in: ${OUT_DIR}"

