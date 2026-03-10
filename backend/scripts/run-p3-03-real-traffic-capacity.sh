#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
TRAFFIC_PROFILE="${1:-${ROOT_DIR}/source/dts-mlops/metro/data/test/rollout/traffic-profile-metro-demo.json}"
DATASET_SUMMARY="${2:-}"
STREAM_SUMMARY="${3:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-03/${TS}"
LINE_IDS="${LINE_IDS:-shl9,shl10,shl11}"
PEAK_MULTIPLIERS="${PEAK_MULTIPLIERS:-1,3,5}"

if [[ -z "${DATASET_SUMMARY}" ]]; then
  DATASET_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/*/dataset-summary.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p1-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${TRAFFIC_PROFILE}" || ! -f "${TRAFFIC_PROFILE}" ]]; then
  echo "ERROR: traffic profile not found: ${TRAFFIC_PROFILE}" >&2
  exit 2
fi
if [[ -z "${DATASET_SUMMARY}" || ! -f "${DATASET_SUMMARY}" ]]; then
  echo "ERROR: dataset summary not found. pass as second arg." >&2
  exit 3
fi
if [[ -z "${STREAM_SUMMARY}" || ! -f "${STREAM_SUMMARY}" ]]; then
  echo "ERROR: stream summary not found. pass as third arg." >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.rollout.capacity_plan \
  --dataset-summary "${DATASET_SUMMARY}" \
  --stream-summary "${STREAM_SUMMARY}" \
  --traffic-profile "${TRAFFIC_PROFILE}" \
  --line-ids "${LINE_IDS}" \
  --peak-multipliers "${PEAK_MULTIPLIERS}" \
  --output-dir "${OUT_DIR}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p3-03 artifacts in: ${OUT_DIR}"
