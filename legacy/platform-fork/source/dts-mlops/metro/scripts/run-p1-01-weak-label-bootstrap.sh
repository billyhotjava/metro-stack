#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATASET_DIR="${1:-}"
SCORING_DIR="${2:-}"
OPS_FEEDBACK_JSONL="${OPS_FEEDBACK_JSONL:-}"
NORMAL_SCORE_QUANTILE="${NORMAL_SCORE_QUANTILE:-0.6}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ROOT_DIR}/worklog/v3.0.1/MLops/metro/raw/p1-01/${TS}"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${SCORING_DIR}" ]]; then
  SCORING_DIR="$(ls -1dt "${ROOT_DIR}"/worklog/v3.0.1/MLops/metro/raw/p0-04/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi

if [[ -z "${SCORING_DIR}" || ! -d "${SCORING_DIR}" ]]; then
  echo "ERROR: scoring dir not found. pass as second arg." >&2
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
  "${VENV_DIR}/bin/python" -m metro_mlops.labels.bootstrap_weak_labels
  --dataset-dir "${DATASET_DIR}"
  --scoring-dir "${SCORING_DIR}"
  --output-dir "${OUT_DIR}"
  --normal-score-quantile "${NORMAL_SCORE_QUANTILE}"
)

if [[ -n "${OPS_FEEDBACK_JSONL}" ]]; then
  CMD+=(--ops-feedback-jsonl "${OPS_FEEDBACK_JSONL}")
fi

"${CMD[@]}" | tee "${OUT_DIR}/run.log"

echo "Saved weak-label artifacts in: ${OUT_DIR}"
