#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATASET_DIR="${1:-}"
EPOCHS="${EPOCHS:-4}"
BATCH_SIZE="${BATCH_SIZE:-64}"
LR="${LR:-0.001}"
WEIGHT_DECAY="${WEIGHT_DECAY:-0.00001}"
PATIENCE="${PATIENCE:-2}"
THRESHOLD_QUANTILE="${THRESHOLD_QUANTILE:-0.995}"
SEED="${SEED:-20260220}"
DEVICE="${DEVICE:-cpu}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p1-04/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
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

"${VENV_DIR}/bin/python" -m metro_mlops.training.compare_lstm_family \
  --dataset-dir "${DATASET_DIR}" \
  --output-dir "${OUT_DIR}" \
  --epochs "${EPOCHS}" \
  --batch-size "${BATCH_SIZE}" \
  --lr "${LR}" \
  --weight-decay "${WEIGHT_DECAY}" \
  --patience "${PATIENCE}" \
  --threshold-quantile "${THRESHOLD_QUANTILE}" \
  --seed "${SEED}" \
  --device "${DEVICE}" \
  --python-bin "${VENV_DIR}/bin/python" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p1-04 artifacts in: ${OUT_DIR}"
