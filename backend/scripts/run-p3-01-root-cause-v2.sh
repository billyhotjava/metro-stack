#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
EVENTS_CSV="${1:-}"
DATASET_DIR="${2:-}"
MODEL_DIR="${3:-}"
TOPK="${TOPK:-5}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-01/${TS}"

if [[ -z "${EVENTS_CSV}" ]]; then
  EVENTS_CSV="$(ls -1dt "${ARTIFACT_ROOT}"/p1-03/*/denoised-events.csv 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${MODEL_DIR}" ]]; then
  MODEL_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p2-03/*/retrain 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${EVENTS_CSV}" || ! -f "${EVENTS_CSV}" ]]; then
  echo "ERROR: events csv not found." >&2
  exit 2
fi
if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found." >&2
  exit 3
fi
if [[ -z "${MODEL_DIR}" || ! -d "${MODEL_DIR}" ]]; then
  echo "ERROR: model dir not found." >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.integration.root_cause_explainer \
  --dataset-dir "${DATASET_DIR}" \
  --model-dir "${MODEL_DIR}" \
  --events-csv "${EVENTS_CSV}" \
  --output-dir "${OUT_DIR}" \
  --topk "${TOPK}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p3-01 artifacts in: ${OUT_DIR}"
