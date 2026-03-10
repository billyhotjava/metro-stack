#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
TRAFFIC_PROFILE="${1:-}"
DATASET_SUMMARY="${2:-}"
STREAM_SUMMARY="${3:-}"
DATA_DIR="${4:-/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708}"
PEAK_QUANTILE="${PEAK_QUANTILE:-0.95}"
MIN_PEAK_MULTIPLIER="${MIN_PEAK_MULTIPLIER:-3.0}"
MAX_PEAK_MULTIPLIER="${MAX_PEAK_MULTIPLIER:-12.0}"
RESOURCE_TIER_MAP="${RESOURCE_TIER_MAP:-shl9:standard,shl10:standard-plus}"
MIN_TEMPLATE_LINE_COUNT="${MIN_TEMPLATE_LINE_COUNT:-2}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-03/${TS}"

if [[ -z "${DATASET_SUMMARY}" ]]; then
  DATASET_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/*/dataset-summary.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p2-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_SUMMARY}" || ! -f "${DATASET_SUMMARY}" ]]; then
  echo "ERROR: dataset summary not found." >&2
  exit 2
fi
if [[ -z "${STREAM_SUMMARY}" || ! -f "${STREAM_SUMMARY}" ]]; then
  echo "ERROR: stream summary not found." >&2
  exit 3
fi
if [[ -z "${TRAFFIC_PROFILE}" && ! -d "${DATA_DIR}" ]]; then
  echo "ERROR: data dir not found: ${DATA_DIR}" >&2
  exit 4
fi
if [[ -n "${TRAFFIC_PROFILE}" && ! -f "${TRAFFIC_PROFILE}" ]]; then
  echo "ERROR: traffic profile not found: ${TRAFFIC_PROFILE}" >&2
  exit 5
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

PROFILE_JSON="${TRAFFIC_PROFILE}"
if [[ -z "${PROFILE_JSON}" ]]; then
  PROFILE_JSON="${OUT_DIR}/traffic-profile-real.json"
  "${VENV_DIR}/bin/python" -m metro_mlops.rollout.build_traffic_profile \
    --data-dir "${DATA_DIR}" \
    --output-json "${PROFILE_JSON}" \
    --summary-json "${OUT_DIR}/traffic-profile-summary.json" \
    --line-stats-csv "${OUT_DIR}/line-traffic-stats.csv" \
    --peak-quantile "${PEAK_QUANTILE}" \
    --min-peak-multiplier "${MIN_PEAK_MULTIPLIER}" \
    --max-peak-multiplier "${MAX_PEAK_MULTIPLIER}" \
    --resource-tier-map "${RESOURCE_TIER_MAP}" \
    | tee "${OUT_DIR}/profile-run.log"

  "${VENV_DIR}/bin/python" - "${PROFILE_JSON}" "${MIN_TEMPLATE_LINE_COUNT}" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
min_line_count = int(sys.argv[2])
obj = json.loads(path.read_text(encoding="utf-8"))
lines = obj.get("lines", [])
if len(lines) < min_line_count and lines:
    base = dict(lines[0])
    base_id = str(base.get("line_id", "shl9"))
    existing_ids = {str(item.get("line_id", "")) for item in lines}
    candidate_ids = ["shl10", "shl11", "shl12", "shl13"]
    idx = 0
    while len(lines) < min_line_count:
        line_id = candidate_ids[idx] if idx < len(candidate_ids) else f"{base_id}_tpl{idx+1}"
        idx += 1
        if line_id in existing_ids:
            continue
        clone = dict(base)
        clone["line_id"] = line_id
        clone["line_name"] = f"metro-{line_id}"
        clone["base_wps"] = round(float(base.get("base_wps", 1.0)) * 0.85, 6)
        clone["peak_multiplier"] = round(float(base.get("peak_multiplier", 3.0)) * 1.05, 6)
        clone["resource_tier"] = "standard-plus"
        lines.append(clone)
        existing_ids.add(line_id)

    obj["lines"] = lines
    obj.setdefault("meta", {})
    obj["meta"]["template_expanded"] = True
    obj["meta"]["template_expanded_min_line_count"] = min_line_count
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
fi

"${VENV_DIR}/bin/python" -m metro_mlops.rollout.capacity_plan \
  --dataset-summary "${DATASET_SUMMARY}" \
  --stream-summary "${STREAM_SUMMARY}" \
  --traffic-profile "${PROFILE_JSON}" \
  --output-dir "${OUT_DIR}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p3-03 artifacts in: ${OUT_DIR}"
