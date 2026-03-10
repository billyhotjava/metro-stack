#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
EVENTS_CSV="${1:-}"
MERGE_GAP_SECONDS="${MERGE_GAP_SECONDS:-120}"
MAX_EVENTS_PER_HOUR="${MAX_EVENTS_PER_HOUR:-3}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.1/MLops/metro/raw/p1-03/${TS}"

if [[ -z "${EVENTS_CSV}" ]]; then
  EVENTS_CSV="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p1-02/*/selected-alert-events.csv 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${EVENTS_CSV}" || ! -f "${EVENTS_CSV}" ]]; then
  echo "ERROR: events csv not found. pass as first arg." >&2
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

"${VENV_DIR}/bin/python" -m metro_mlops.scoring.alert_denoise_v2 \
  --events-csv "${EVENTS_CSV}" \
  --output-dir "${OUT_DIR}" \
  --merge-gap-seconds "${MERGE_GAP_SECONDS}" \
  --max-events-per-hour "${MAX_EVENTS_PER_HOUR}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p1-03 artifacts in: ${OUT_DIR}"
