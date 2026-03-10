#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
SCORING_ROOT="${1:-${ARTIFACT_ROOT}/p0-04}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-06/${TS}"
LOOKBACK_RUNS="${LOOKBACK_RUNS:-10}"
MIN_RUNS="${MIN_RUNS:-2}"
THRESHOLD_QUANTILES="${THRESHOLD_QUANTILES:-0.99,0.995,0.997,0.999,0.9995}"
MIN_EVENT_WINDOWS_LIST="${MIN_EVENT_WINDOWS_LIST:-2,3,4}"
MAX_GAP_WINDOWS_LIST="${MAX_GAP_WINDOWS_LIST:-0,1,2}"
TARGET_ALERT_RATIO="${TARGET_ALERT_RATIO:-0.02}"
TARGET_EVENTS_PER_HOUR="${TARGET_EVENTS_PER_HOUR:-0.5}"
STABILITY_WEIGHT="${STABILITY_WEIGHT:-0.2}"

if [[ ! -d "${SCORING_ROOT}" ]]; then
  echo "ERROR: scoring root not found: ${SCORING_ROOT}" >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.thresholds.rolling_no_label_tuning \
  --scoring-root "${SCORING_ROOT}" \
  --output-dir "${OUT_DIR}" \
  --repo-root "${ROOT_DIR}" \
  --lookback-runs "${LOOKBACK_RUNS}" \
  --min-runs "${MIN_RUNS}" \
  --threshold-quantiles "${THRESHOLD_QUANTILES}" \
  --min-event-windows-list "${MIN_EVENT_WINDOWS_LIST}" \
  --max-gap-windows-list "${MAX_GAP_WINDOWS_LIST}" \
  --target-alert-ratio "${TARGET_ALERT_RATIO}" \
  --target-events-per-hour "${TARGET_EVENTS_PER_HOUR}" \
  --stability-weight "${STABILITY_WEIGHT}" \
  | tee "${OUT_DIR}/run.log"

if [[ -f "${OUT_DIR}/apply-stable-config.sh" ]]; then
  chmod +x "${OUT_DIR}/apply-stable-config.sh"
fi

echo "Saved p3-06 artifacts in: ${OUT_DIR}"
