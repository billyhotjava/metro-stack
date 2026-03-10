#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_DIR="${1:-}"
WEAK_LABEL_WINDOW_FILE="${2:-}"
TARGET_SCORE="${TARGET_SCORE:-0.677}"
MAX_TRIALS="${MAX_TRIALS:-6}"
EPOCHS="${EPOCHS:-3}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.1/MLops/metro/raw/p1-05/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${WEAK_LABEL_WINDOW_FILE}" ]]; then
  WEAK_LABEL_WINDOW_FILE="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p1-01/*/weak-labels-window.csv 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${WEAK_LABEL_WINDOW_FILE}" || ! -f "${WEAK_LABEL_WINDOW_FILE}" ]]; then
  echo "ERROR: weak label window file not found. pass as second arg." >&2
  exit 3
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="/tmp/metro_mlops_venv"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${ROOT_DIR}/source/dts-mlops/metro/src:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

"${VENV_DIR}/bin/python" -m metro_mlops.training.hyperparam_search_target \
  --dataset-dir "${DATASET_DIR}" \
  --weak-label-window-file "${WEAK_LABEL_WINDOW_FILE}" \
  --output-dir "${OUT_DIR}" \
  --target-score "${TARGET_SCORE}" \
  --max-trials "${MAX_TRIALS}" \
  --epochs "${EPOCHS}" \
  --python-bin "${VENV_DIR}/bin/python" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p1-05 artifacts in: ${OUT_DIR}"
