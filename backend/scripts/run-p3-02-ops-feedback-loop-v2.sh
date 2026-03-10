#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
REGISTRY_FILE="${1:-}"
EVENTS_CSV="${2:-}"
STREAM_SUMMARY="${3:-}"
DATASET_DIR="${4:-}"
SCORING_DIR="${5:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-02/${TS}"
STATE_FILE="${OUT_DIR}/ops-center-state.json"
LABEL_OUT_DIR="${OUT_DIR}/feedback-labels"

if [[ -z "${REGISTRY_FILE}" ]]; then
  REGISTRY_FILE="$(ls -1dt "${ARTIFACT_ROOT}"/p2-04/*/model-registry.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${EVENTS_CSV}" ]]; then
  EVENTS_CSV="$(ls -1dt "${ARTIFACT_ROOT}"/p1-03/*/denoised-events.csv 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${STREAM_SUMMARY}" ]]; then
  STREAM_SUMMARY="$(ls -1dt "${ARTIFACT_ROOT}"/p2-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${SCORING_DIR}" ]]; then
  SCORING_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-04/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${REGISTRY_FILE}" || ! -f "${REGISTRY_FILE}" ]]; then
  echo "ERROR: registry file not found." >&2
  exit 2
fi
if [[ -z "${EVENTS_CSV}" || ! -f "${EVENTS_CSV}" ]]; then
  echo "ERROR: events csv not found." >&2
  exit 3
fi
if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found." >&2
  exit 4
fi
if [[ -z "${SCORING_DIR}" || ! -d "${SCORING_DIR}" ]]; then
  echo "ERROR: scoring dir not found." >&2
  exit 5
fi

mkdir -p "${OUT_DIR}" "${LABEL_OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.integration.ops_center
  --registry-file "${REGISTRY_FILE}"
  --events-csv "${EVENTS_CSV}"
  --output-dir "${OUT_DIR}"
  --state-file "${STATE_FILE}"
)
if [[ -n "${STREAM_SUMMARY}" && -f "${STREAM_SUMMARY}" ]]; then
  CMD+=(--stream-summary "${STREAM_SUMMARY}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run-initial.log"
cp "${OUT_DIR}/ops-center-dashboard.json" "${OUT_DIR}/ops-center-dashboard-initial.json"

EVENT_ID="$(${VENV_DIR}/bin/python - "${OUT_DIR}/ops-center-dashboard.json" <<'PY'
import json
import sys
from pathlib import Path
payload = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
events = payload.get('events', [])
if not events:
    print(0)
    raise SystemExit
high = [e for e in events if e.get('severity') == 'high']
print(high[0]['event_id'] if high else events[0]['event_id'])
PY
)"

if [[ "${EVENT_ID}" != "0" ]]; then
  CMD_ACTION=(
    "${VENV_DIR}/bin/python" -m metro_mlops.integration.ops_center
    --registry-file "${REGISTRY_FILE}"
    --events-csv "${EVENTS_CSV}"
    --output-dir "${OUT_DIR}"
    --state-file "${STATE_FILE}"
    --confirm-event-id "${EVENT_ID}"
    --ticket-event-id "${EVENT_ID}"
  )
  if [[ -n "${STREAM_SUMMARY}" && -f "${STREAM_SUMMARY}" ]]; then
    CMD_ACTION+=(--stream-summary "${STREAM_SUMMARY}")
  fi
  "${CMD_ACTION[@]}" | tee "${OUT_DIR}/run-action.log"
  cp "${OUT_DIR}/ops-center-dashboard.json" "${OUT_DIR}/ops-center-dashboard-final.json"
fi

"${VENV_DIR}/bin/python" -m metro_mlops.labels.bootstrap_weak_labels \
  --dataset-dir "${DATASET_DIR}" \
  --scoring-dir "${SCORING_DIR}" \
  --output-dir "${LABEL_OUT_DIR}" \
  --ops-feedback-jsonl "${OUT_DIR}/ticket-actions.jsonl" \
  | tee "${OUT_DIR}/feedback-label.log"

"${VENV_DIR}/bin/python" - "${OUT_DIR}" "${LABEL_OUT_DIR}" "${EVENT_ID}" <<'PY'
import json
import sys
from pathlib import Path

out_dir = Path(sys.argv[1])
label_dir = Path(sys.argv[2])
event_id = int(sys.argv[3])
summary = json.loads((label_dir / "weak-label-summary.json").read_text(encoding="utf-8"))
ops_summary = json.loads((out_dir / "ops-center-summary.json").read_text(encoding="utf-8"))
loop_summary = {
    "timestamp": ops_summary.get("timestamp", ""),
    "event_id_operated": event_id,
    "ops_event_total": ops_summary.get("event_total", 0),
    "ops_status_counts": ops_summary.get("status_counts", {}),
    "ticket_actions_file": str(out_dir / "ticket-actions.jsonl"),
    "feedback_label_stats": summary.get("weak_label_stats", {}),
    "feedback_event_count": summary.get("feedback_event_count", 0),
    "closed_loop_effective": bool(summary.get("feedback_event_count", 0) > 0),
}
(out_dir / "feedback-loop-summary.json").write_text(json.dumps(loop_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(loop_summary, ensure_ascii=False, indent=2))
PY

echo "Saved p3-02 artifacts in: ${OUT_DIR}"
