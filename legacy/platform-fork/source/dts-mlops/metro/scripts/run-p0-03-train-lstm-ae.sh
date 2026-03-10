#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_DIR="${1:-}"
EPOCHS="${EPOCHS:-8}"
BATCH_SIZE="${BATCH_SIZE:-64}"
HIDDEN_SIZE="${HIDDEN_SIZE:-64}"
LATENT_SIZE="${LATENT_SIZE:-16}"
NUM_LAYERS="${NUM_LAYERS:-1}"
BIDIRECTIONAL="${BIDIRECTIONAL:-0}"
LR="${LR:-0.001}"
WEIGHT_DECAY="${WEIGHT_DECAY:-0.00001}"
GRAD_CLIP="${GRAD_CLIP:-1.0}"
PATIENCE="${PATIENCE:-3}"
THRESHOLD_QUANTILE="${THRESHOLD_QUANTILE:-0.995}"
SEED="${SEED:-20260220}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.1/MLops/metro/raw/p0-03/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="/tmp/metro_mlops_venv"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${ROOT_DIR}/source/dts-mlops/metro/src:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1
CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.training.train_lstm_ae
  --dataset-dir "${DATASET_DIR}"
  --output-dir "${OUT_DIR}"
  --epochs "${EPOCHS}"
  --batch-size "${BATCH_SIZE}"
  --hidden-size "${HIDDEN_SIZE}"
  --latent-size "${LATENT_SIZE}"
  --num-layers "${NUM_LAYERS}"
  --lr "${LR}"
  --weight-decay "${WEIGHT_DECAY}"
  --grad-clip "${GRAD_CLIP}"
  --patience "${PATIENCE}"
  --threshold-quantile "${THRESHOLD_QUANTILE}"
  --seed "${SEED}"
)

if [[ "${BIDIRECTIONAL}" == "1" ]]; then
  CMD+=(--bidirectional)
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved training artifacts in: ${OUT_DIR}"
