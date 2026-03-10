#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
EVENTS_JSONL="${1:-}"
SCORES_JSONL="${2:-}"
DUPLICATE_FACTOR="${DUPLICATE_FACTOR:-2}"
REPLAY_START="${REPLAY_START:-}"
REPLAY_END="${REPLAY_END:-}"
SLA_LATENCY_TARGET_MS="${SLA_LATENCY_TARGET_MS:-60000}"
SLA_REPLAY_TARGET_MS="${SLA_REPLAY_TARGET_MS:-60000}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.0/MLops/metro/raw/p2-02/${TS}"

if [[ -z "${EVENTS_JSONL}" ]]; then
  EVENTS_JSONL="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p1-02/*/stream-events.jsonl 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${SCORES_JSONL}" ]]; then
  SCORES_JSONL="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.0/MLops/metro/raw/p1-02/*/stream-scores.jsonl 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${EVENTS_JSONL}" || ! -f "${EVENTS_JSONL}" ]]; then
  echo "ERROR: events jsonl not found. pass as first arg." >&2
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

CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.reliability.replay_idempotency
  --events-jsonl "${EVENTS_JSONL}"
  --output-dir "${OUT_DIR}"
  --duplicate-factor "${DUPLICATE_FACTOR}"
  --sla-latency-target-ms "${SLA_LATENCY_TARGET_MS}"
  --sla-replay-target-ms "${SLA_REPLAY_TARGET_MS}"
)

if [[ -n "${SCORES_JSONL}" && -f "${SCORES_JSONL}" ]]; then
  CMD+=(--scores-jsonl "${SCORES_JSONL}")
fi
if [[ -n "${REPLAY_START}" ]]; then
  CMD+=(--replay-start "${REPLAY_START}")
fi
if [[ -n "${REPLAY_END}" ]]; then
  CMD+=(--replay-end "${REPLAY_END}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved p2-02 artifacts in: ${OUT_DIR}"

