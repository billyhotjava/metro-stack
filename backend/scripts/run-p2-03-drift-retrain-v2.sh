#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
BASELINE_WINDOW_SCORES="${1:-}"
CURRENT_STREAM_SCORES="${2:-}"
DATASET_DIR="${3:-}"
FORCE_TRIGGER="${FORCE_TRIGGER:-1}"
KS_THRESHOLD="${KS_THRESHOLD:-0.12}"
PSI_THRESHOLD="${PSI_THRESHOLD:-0.2}"
ALERT_RATE_DELTA_THRESHOLD="${ALERT_RATE_DELTA_THRESHOLD:-0.03}"
RETRAIN_EPOCHS="${RETRAIN_EPOCHS:-1}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-03/${TS}"

if [[ -z "${BASELINE_WINDOW_SCORES}" ]]; then
  BASELINE_WINDOW_SCORES="$(ls -1dt "${ARTIFACT_ROOT}"/p0-04/*/window-scores.csv 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${CURRENT_STREAM_SCORES}" ]]; then
  CURRENT_STREAM_SCORES="$(ls -1dt "${ARTIFACT_ROOT}"/p2-02/*/stream-scores.jsonl 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${BASELINE_WINDOW_SCORES}" || ! -f "${BASELINE_WINDOW_SCORES}" ]]; then
  echo "ERROR: baseline window-scores csv not found." >&2
  exit 2
fi
if [[ -z "${CURRENT_STREAM_SCORES}" || ! -f "${CURRENT_STREAM_SCORES}" ]]; then
  echo "ERROR: current stream-scores jsonl not found." >&2
  exit 3
fi
if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found." >&2
  exit 4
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
  "${VENV_DIR}/bin/python" -m metro_mlops.training.drift_monitor_retrain
  --baseline-window-scores "${BASELINE_WINDOW_SCORES}"
  --current-stream-scores "${CURRENT_STREAM_SCORES}"
  --output-dir "${OUT_DIR}"
  --dataset-dir "${DATASET_DIR}"
  --ks-threshold "${KS_THRESHOLD}"
  --psi-threshold "${PSI_THRESHOLD}"
  --alert-rate-delta-threshold "${ALERT_RATE_DELTA_THRESHOLD}"
  --retrain-epochs "${RETRAIN_EPOCHS}"
  --python-bin "${VENV_DIR}/bin/python"
)

if [[ "${FORCE_TRIGGER}" == "1" ]]; then
  CMD+=(--force-trigger)
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved p2-03 artifacts in: ${OUT_DIR}"
