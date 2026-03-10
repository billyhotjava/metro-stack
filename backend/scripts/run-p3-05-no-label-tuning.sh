#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
SCORING_DIR="${1:-}"
MODEL_DIR="${2:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-05/${TS}"
THRESHOLD_QUANTILES="${THRESHOLD_QUANTILES:-0.99,0.995,0.997,0.999,0.9995}"
MIN_EVENT_WINDOWS_LIST="${MIN_EVENT_WINDOWS_LIST:-2,3,4}"
MAX_GAP_WINDOWS_LIST="${MAX_GAP_WINDOWS_LIST:-0,1,2}"
TARGET_ALERT_RATIO="${TARGET_ALERT_RATIO:-0.02}"
TARGET_EVENTS_PER_HOUR="${TARGET_EVENTS_PER_HOUR:-0.5}"

if [[ -z "${SCORING_DIR}" ]]; then
  SCORING_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-04/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${SCORING_DIR}" || ! -d "${SCORING_DIR}" ]]; then
  echo "ERROR: scoring dir not found. pass as first arg." >&2
  exit 2
fi

if [[ -z "${MODEL_DIR}" ]]; then
  MODEL_DIR="$(python3 - <<'PY' "${SCORING_DIR}" "${ROOT_DIR}"
import json
import os
import sys
scoring_dir = sys.argv[1]
root_dir = sys.argv[2]
path = os.path.join(scoring_dir, 'scoring-summary.json')
if not os.path.exists(path):
    print('')
    raise SystemExit(0)
with open(path, 'r', encoding='utf-8') as fp:
    obj = json.load(fp)
model_dir = str(obj.get('model_dir', '')).strip()
if model_dir and not os.path.isabs(model_dir):
    model_dir = os.path.join(root_dir, model_dir)
print(model_dir)
PY
)"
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
  "${VENV_DIR}/bin/python" -m metro_mlops.thresholds.no_label_tuning
  --scoring-dir "${SCORING_DIR}"
  --output-dir "${OUT_DIR}"
  --threshold-quantiles "${THRESHOLD_QUANTILES}"
  --min-event-windows-list "${MIN_EVENT_WINDOWS_LIST}"
  --max-gap-windows-list "${MAX_GAP_WINDOWS_LIST}"
  --target-alert-ratio "${TARGET_ALERT_RATIO}"
  --target-events-per-hour "${TARGET_EVENTS_PER_HOUR}"
)

if [[ -n "${MODEL_DIR}" && -d "${MODEL_DIR}" ]]; then
  CMD+=(--model-dir "${MODEL_DIR}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

if [[ -f "${OUT_DIR}/apply-best-config.sh" ]]; then
  chmod +x "${OUT_DIR}/apply-best-config.sh"
fi

echo "Saved p3-05 artifacts in: ${OUT_DIR}"
