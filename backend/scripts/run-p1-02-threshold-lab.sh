#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
SCORING_DIR="${1:-}"
WEAK_LABEL_WINDOW_FILE="${2:-}"
STATIC_QUANTILE="${STATIC_QUANTILE:-0.995}"
EWMA_ALPHA="${EWMA_ALPHA:-0.15}"
EWMA_Z="${EWMA_Z:-3.0}"
POT_TAIL_QUANTILE="${POT_TAIL_QUANTILE:-0.98}"
POT_RISK="${POT_RISK:-0.01}"
HYSTERESIS_LOW_RATIO="${HYSTERESIS_LOW_RATIO:-0.85}"
MIN_EVENT_WINDOWS="${MIN_EVENT_WINDOWS:-2}"
MAX_GAP_WINDOWS="${MAX_GAP_WINDOWS:-1}"
TARGET_ALERT_RATIO="${TARGET_ALERT_RATIO:-0.02}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p1-02/${TS}"

if [[ -z "${SCORING_DIR}" ]]; then
  SCORING_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-04/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${WEAK_LABEL_WINDOW_FILE}" ]]; then
  WEAK_LABEL_WINDOW_FILE="$(ls -1dt "${ARTIFACT_ROOT}"/p1-01/*/weak-labels-window.csv 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${SCORING_DIR}" || ! -d "${SCORING_DIR}" ]]; then
  echo "ERROR: scoring dir not found. pass as first arg." >&2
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
  "${VENV_DIR}/bin/python" -m metro_mlops.thresholds.threshold_lab_v2
  --scoring-dir "${SCORING_DIR}"
  --output-dir "${OUT_DIR}"
  --static-quantile "${STATIC_QUANTILE}"
  --ewma-alpha "${EWMA_ALPHA}"
  --ewma-z "${EWMA_Z}"
  --pot-tail-quantile "${POT_TAIL_QUANTILE}"
  --pot-risk "${POT_RISK}"
  --hysteresis-low-ratio "${HYSTERESIS_LOW_RATIO}"
  --min-event-windows "${MIN_EVENT_WINDOWS}"
  --max-gap-windows "${MAX_GAP_WINDOWS}"
  --target-alert-ratio "${TARGET_ALERT_RATIO}"
)

if [[ -n "${WEAK_LABEL_WINDOW_FILE}" && -f "${WEAK_LABEL_WINDOW_FILE}" ]]; then
  CMD+=(--weak-label-window-file "${WEAK_LABEL_WINDOW_FILE}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved threshold-lab artifacts in: ${OUT_DIR}"
