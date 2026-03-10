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
SPLIT="${SPLIT:-valid}"
EMIT_INTERVAL_MS="${EMIT_INTERVAL_MS:-1}"
HOTLOAD_CHECK_INTERVAL="${HOTLOAD_CHECK_INTERVAL:-20}"
MIN_EVENT_WINDOWS="${MIN_EVENT_WINDOWS:-2}"
MAX_GAP_WINDOWS="${MAX_GAP_WINDOWS:-1}"
AUTO_HOTLOAD_DEMO="${AUTO_HOTLOAD_DEMO:-1}"
HOTLOAD_DELAY_SECONDS="${HOTLOAD_DELAY_SECONDS:-0.3}"
HOTLOAD_FACTOR="${HOTLOAD_FACTOR:-0.95}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-02/${TS}"
THRESHOLD_CONFIG="${OUT_DIR}/threshold-runtime.json"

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
    MODEL_DIR="$(${VENV_DIR}/bin/python -m metro_mlops.registry.model_registry resolve --registry-file "${MODEL_REGISTRY_FILE}" --stage "${MODEL_STAGE}" --field artifact_dir)"
  else
    MODEL_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-03/* 2>/dev/null | head -n 1 || true)"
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

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

"${VENV_DIR}/bin/python" - "${MODEL_DIR}" "${THRESHOLD_CONFIG}" <<'PY'
import json
import sys
from pathlib import Path
model_dir = Path(sys.argv[1])
config_path = Path(sys.argv[2])
metrics = json.loads((model_dir / "training-metrics.json").read_text(encoding="utf-8"))
payload = {
    "version": "runtime_v1",
    "threshold": float(metrics.get("threshold", 1.0)),
    "updated_at": metrics.get("timestamp", ""),
}
config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False))
PY

if [[ "${AUTO_HOTLOAD_DEMO}" == "1" ]]; then
  (
    sleep "${HOTLOAD_DELAY_SECONDS}"
    "${VENV_DIR}/bin/python" - "${THRESHOLD_CONFIG}" "${HOTLOAD_FACTOR}" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
cfg_path = Path(sys.argv[1])
factor = float(sys.argv[2])
cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
cfg["threshold"] = float(cfg["threshold"]) * factor
cfg["version"] = "runtime_v2_hotload"
cfg["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(cfg, ensure_ascii=False))
PY
  ) > "${OUT_DIR}/hotload-update.log" 2>&1 &
fi

"${VENV_DIR}/bin/python" -m metro_mlops.flink.simulate_stream_scoring \
  --dataset-dir "${DATASET_DIR}" \
  --model-dir "${MODEL_DIR}" \
  --output-dir "${OUT_DIR}" \
  --split "${SPLIT}" \
  --threshold-config-file "${THRESHOLD_CONFIG}" \
  --hotload-check-interval "${HOTLOAD_CHECK_INTERVAL}" \
  --emit-interval-ms "${EMIT_INTERVAL_MS}" \
  --min-event-windows "${MIN_EVENT_WINDOWS}" \
  --max-gap-windows "${MAX_GAP_WINDOWS}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p2-02 artifacts in: ${OUT_DIR}"
