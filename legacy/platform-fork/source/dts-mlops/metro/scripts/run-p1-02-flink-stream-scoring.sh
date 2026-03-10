#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_DIR="${1:-}"
MODEL_DIR="${2:-}"
MODEL_REGISTRY_FILE="${MODEL_REGISTRY_FILE:-}"
MODEL_STAGE="${MODEL_STAGE:-prod}"
SPLIT="${SPLIT:-valid}"
EMIT_INTERVAL_MS="${EMIT_INTERVAL_MS:-0}"
MIN_EVENT_WINDOWS="${MIN_EVENT_WINDOWS:-2}"
MAX_GAP_WINDOWS="${MAX_GAP_WINDOWS:-1}"
THRESHOLD="${THRESHOLD:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.0/MLops/metro/raw/p1-02/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${MODEL_DIR}" ]]; then
  if [[ -n "${MODEL_REGISTRY_FILE}" && -f "${MODEL_REGISTRY_FILE}" ]]; then
    VENV_DIR="/tmp/metro_mlops_venv"
    if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
      python3 -m venv "${VENV_DIR}"
    fi
    "${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"
    export PYTHONPATH="${ROOT_DIR}/source/dts-mlops/metro/src:${PYTHONPATH:-}"
    export PYTHONDONTWRITEBYTECODE=1
    MODEL_DIR="$("${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry resolve \
      --registry-file "${MODEL_REGISTRY_FILE}" \
      --stage "${MODEL_STAGE}" \
      --field artifact_dir)"
  else
    MODEL_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p0-03/* 2>/dev/null | head -n 1 || true)"
  fi
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${MODEL_DIR}" || ! -d "${MODEL_DIR}" ]]; then
  echo "ERROR: model dir not found. pass as second arg." >&2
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

CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.flink.simulate_stream_scoring
  --dataset-dir "${DATASET_DIR}"
  --model-dir "${MODEL_DIR}"
  --output-dir "${OUT_DIR}"
  --split "${SPLIT}"
  --emit-interval-ms "${EMIT_INTERVAL_MS}"
  --min-event-windows "${MIN_EVENT_WINDOWS}"
  --max-gap-windows "${MAX_GAP_WINDOWS}"
)

if [[ -n "${THRESHOLD}" ]]; then
  CMD+=(--threshold "${THRESHOLD}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved p1-02 artifacts in: ${OUT_DIR}"
