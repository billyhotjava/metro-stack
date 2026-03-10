#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_SUMMARY="${1:-}"
STREAM_SUMMARY="${2:-}"
LINE_IDS="${LINE_IDS:-shl9,shl10}"
PEAK_MULTIPLIERS="${PEAK_MULTIPLIERS:-1,3,5}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.0/MLops/metro/raw/p3-02/${TS}"

if [[ -z "${DATASET_SUMMARY}" ]]; then
  DATASET_SUMMARY="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p0-02/*/dataset-summary.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p1-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_SUMMARY}" || ! -f "${DATASET_SUMMARY}" ]]; then
  echo "ERROR: dataset summary not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${STREAM_SUMMARY}" || ! -f "${STREAM_SUMMARY}" ]]; then
  echo "ERROR: stream summary not found. pass as second arg." >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.rollout.capacity_plan \
  --dataset-summary "${DATASET_SUMMARY}" \
  --stream-summary "${STREAM_SUMMARY}" \
  --line-ids "${LINE_IDS}" \
  --peak-multipliers "${PEAK_MULTIPLIERS}" \
  --output-dir "${OUT_DIR}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p3-02 artifacts in: ${OUT_DIR}"

