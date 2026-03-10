#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATA_DIR="${1:-/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708}"
DATASET_SUMMARY="${2:-}"
STREAM_SUMMARY="${3:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-04/${TS}"
CAPACITY_DIR="${OUT_DIR}/capacity"
PEAK_QUANTILE="${PEAK_QUANTILE:-0.95}"
MIN_PEAK_MULTIPLIER="${MIN_PEAK_MULTIPLIER:-3.0}"
MAX_PEAK_MULTIPLIER="${MAX_PEAK_MULTIPLIER:-12.0}"
RESOURCE_TIER_MAP="${RESOURCE_TIER_MAP:-}"

if [[ -z "${DATASET_SUMMARY}" ]]; then
  DATASET_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/*/dataset-summary.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p1-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ ! -d "${DATA_DIR}" ]]; then
  echo "ERROR: data dir not found: ${DATA_DIR}" >&2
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

mkdir -p "${OUT_DIR}" "${CAPACITY_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

PROFILE_JSON="${OUT_DIR}/traffic-profile-real.json"
SUMMARY_JSON="${OUT_DIR}/traffic-profile-summary.json"
LINE_STATS_CSV="${OUT_DIR}/line-traffic-stats.csv"

PROFILE_CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.rollout.build_traffic_profile
  --data-dir "${DATA_DIR}"
  --output-json "${PROFILE_JSON}"
  --summary-json "${SUMMARY_JSON}"
  --line-stats-csv "${LINE_STATS_CSV}"
  --peak-quantile "${PEAK_QUANTILE}"
  --min-peak-multiplier "${MIN_PEAK_MULTIPLIER}"
  --max-peak-multiplier "${MAX_PEAK_MULTIPLIER}"
)

if [[ -n "${RESOURCE_TIER_MAP}" ]]; then
  PROFILE_CMD+=(--resource-tier-map "${RESOURCE_TIER_MAP}")
fi

"${PROFILE_CMD[@]}" | tee "${OUT_DIR}/profile-run.log"

"${VENV_DIR}/bin/python" -m metro_mlops.rollout.capacity_plan \
  --dataset-summary "${DATASET_SUMMARY}" \
  --stream-summary "${STREAM_SUMMARY}" \
  --traffic-profile "${PROFILE_JSON}" \
  --output-dir "${CAPACITY_DIR}" \
  | tee "${OUT_DIR}/capacity-run.log"

echo "Saved p3-04 artifacts in: ${OUT_DIR}"
