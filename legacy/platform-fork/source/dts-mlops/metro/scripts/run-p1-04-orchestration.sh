#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_DIR="${1:-}"
BASE_MODEL_DIR="${2:-}"
TRAIN_EPOCHS="${TRAIN_EPOCHS:-1}"
MAX_RETRIES="${MAX_RETRIES:-1}"
SPLIT="${SPLIT:-valid}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.0/MLops/metro/raw/p1-04/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p0-02/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${BASE_MODEL_DIR}" ]]; then
  BASE_MODEL_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p0-03/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${BASE_MODEL_DIR}" || ! -d "${BASE_MODEL_DIR}" ]]; then
  echo "ERROR: base model dir not found. pass as second arg." >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.orchestration.run_p1_pipeline \
  --dataset-dir "${DATASET_DIR}" \
  --base-model-dir "${BASE_MODEL_DIR}" \
  --output-dir "${OUT_DIR}" \
  --train-epochs "${TRAIN_EPOCHS}" \
  --max-retries "${MAX_RETRIES}" \
  --split "${SPLIT}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p1-04 artifacts in: ${OUT_DIR}"

