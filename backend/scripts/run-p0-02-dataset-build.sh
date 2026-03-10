#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATA_DIR="${1:-/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708}"
WINDOW_SIZE="${WINDOW_SIZE:-120}"
STRIDE="${STRIDE:-20}"
TRAIN_RATIO="${TRAIN_RATIO:-0.8}"
MAX_MISSING_RATIO="${MAX_MISSING_RATIO:-0.8}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p0-02/${TS}"

mkdir -p "${OUT_DIR}"

if [[ -x "${METRO_VENV_DIR:-/tmp/metro_mlops_venv}/bin/python" ]]; then
  PYTHON_BIN="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}/bin/python"
else
  PYTHON_BIN="python3"
fi

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1
"${PYTHON_BIN}" -m metro_mlops.datasets.build_lstm_ae_dataset \
  --data-dir "${DATA_DIR}" \
  --out-dir "${OUT_DIR}" \
  --window-size "${WINDOW_SIZE}" \
  --stride "${STRIDE}" \
  --train-ratio "${TRAIN_RATIO}" \
  --max-missing-ratio "${MAX_MISSING_RATIO}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved dataset assets in: ${OUT_DIR}"
