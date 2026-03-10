#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATASET_DIR="${1:-}"
MODEL_DIR="${2:-}"
MODEL_REGISTRY_FILE="${MODEL_REGISTRY_FILE:-}"
MODEL_STAGE="${MODEL_STAGE:-prod}"
EVAL_SPLIT="${EVAL_SPLIT:-valid}"
STATIC_QUANTILES="${STATIC_QUANTILES:-0.999,0.995,0.99}"
DYNAMIC_QUANTILE="${DYNAMIC_QUANTILE:-0.995}"
DYNAMIC_LOOKBACK="${DYNAMIC_LOOKBACK:-200}"
MIN_CONSECUTIVE="${MIN_CONSECUTIVE:-2}"
COOLDOWN_WINDOWS="${COOLDOWN_WINDOWS:-3}"
MAX_GAP_WINDOWS="${MAX_GAP_WINDOWS:-1}"
CRITICAL_RATIO="${CRITICAL_RATIO:-2.0}"
MIN_CRITICAL_COVERAGE="${MIN_CRITICAL_COVERAGE:-1.0}"
TOPK_FEATURES="${TOPK_FEATURES:-5}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-01/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${MODEL_DIR}" ]]; then
  if [[ -n "${MODEL_REGISTRY_FILE}" && -f "${MODEL_REGISTRY_FILE}" ]]; then
    VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
    if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
      python3 -m venv "${VENV_DIR}"
    fi
    "${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"
    export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
    export PYTHONDONTWRITEBYTECODE=1
    MODEL_DIR="$("${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry resolve \
      --registry-file "${MODEL_REGISTRY_FILE}" \
      --stage "${MODEL_STAGE}" \
      --field artifact_dir)"
  else
    MODEL_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-03/* 2>/dev/null | head -n 1 || true)"
  fi
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${MODEL_DIR}" || ! -d "${MODEL_DIR}" ]]; then
  echo "ERROR: model dir not found. pass as second arg or by registry." >&2
  exit 3
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

"${VENV_DIR}/bin/python" -m metro_mlops.thresholds.threshold_experiment \
  --dataset-dir "${DATASET_DIR}" \
  --model-dir "${MODEL_DIR}" \
  --output-dir "${OUT_DIR}" \
  --eval-split "${EVAL_SPLIT}" \
  --static-quantiles "${STATIC_QUANTILES}" \
  --dynamic-quantile "${DYNAMIC_QUANTILE}" \
  --dynamic-lookback "${DYNAMIC_LOOKBACK}" \
  --min-consecutive "${MIN_CONSECUTIVE}" \
  --cooldown-windows "${COOLDOWN_WINDOWS}" \
  --max-gap-windows "${MAX_GAP_WINDOWS}" \
  --critical-ratio "${CRITICAL_RATIO}" \
  --min-critical-coverage "${MIN_CRITICAL_COVERAGE}" \
  --topk-features "${TOPK_FEATURES}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p2-01 artifacts in: ${OUT_DIR}"
