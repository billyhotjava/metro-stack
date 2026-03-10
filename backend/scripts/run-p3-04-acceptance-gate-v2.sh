#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p3-04/${TS}"

CONTRACT_SUMMARY="${CONTRACT_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/contract-validation-*.json 2>/dev/null | head -n 1 || true)}"
DATASET_SUMMARY="${DATASET_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/*/dataset-summary.json 2>/dev/null | head -n 1 || true)}"
TRAINING_METRICS="${TRAINING_METRICS:-$(ls -1dt "${ARTIFACT_ROOT}"/p2-03/*/retrain/training-metrics.json 2>/dev/null | head -n 1 || true)}"
SCORING_SUMMARY="${SCORING_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p0-04/*/scoring-summary.json 2>/dev/null | head -n 1 || true)}"
STREAM_SUMMARY="${STREAM_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p2-02/*/stream-summary.json 2>/dev/null | head -n 1 || true)}"
DRIFT_SUMMARY="${DRIFT_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p2-03/*/drift-summary.json 2>/dev/null | head -n 1 || true)}"
REGISTRY_SUMMARY="${REGISTRY_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p2-04/*/registry-summary.json 2>/dev/null | head -n 1 || true)}"
ROOT_CAUSE_SUMMARY="${ROOT_CAUSE_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p3-01/*/root-cause-summary.json 2>/dev/null | head -n 1 || true)}"
FEEDBACK_LOOP_SUMMARY="${FEEDBACK_LOOP_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p3-02/*/feedback-loop-summary.json 2>/dev/null | head -n 1 || true)}"
ROLLOUT_SUMMARY="${ROLLOUT_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p3-03/*/rollout-capacity-summary.json 2>/dev/null | head -n 1 || true)}"

THRESHOLD_LAB_SUMMARY="${THRESHOLD_LAB_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p1-02/*/threshold-lab-summary.json 2>/dev/null | head -n 1 || true)}"
DENOISE_SUMMARY="${DENOISE_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p1-03/*/denoise-summary.json 2>/dev/null | head -n 1 || true)}"
TUNING_SUMMARY="${TUNING_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p1-05/*/tuning-summary.json 2>/dev/null | head -n 1 || true)}"
RELEASE_GATE_CHECKLIST="${RELEASE_GATE_CHECKLIST:-$(ls -1dt "${ARTIFACT_ROOT}"/p2-04/*/release-gate-checklist.json 2>/dev/null | head -n 1 || true)}"
LINE_ROLLOUT_VALIDATION="${LINE_ROLLOUT_VALIDATION:-$(ls -1dt "${ARTIFACT_ROOT}"/p3-03/*/line-rollout-validation.json 2>/dev/null | head -n 1 || true)}"
BUDGET_SUMMARY="${BUDGET_SUMMARY:-$(ls -1dt "${ARTIFACT_ROOT}"/p3-03/*/annual-budget-estimate.json 2>/dev/null | head -n 1 || true)}"

for required_file in \
  "${CONTRACT_SUMMARY}" \
  "${DATASET_SUMMARY}" \
  "${TRAINING_METRICS}" \
  "${SCORING_SUMMARY}" \
  "${STREAM_SUMMARY}" \
  "${DRIFT_SUMMARY}" \
  "${REGISTRY_SUMMARY}" \
  "${ROOT_CAUSE_SUMMARY}" \
  "${FEEDBACK_LOOP_SUMMARY}" \
  "${ROLLOUT_SUMMARY}"; do
  if [[ -z "${required_file}" || ! -f "${required_file}" ]]; then
    echo "ERROR: required evidence file not found: ${required_file}" >&2
    exit 2
  fi
done

mkdir -p "${OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

"${VENV_DIR}/bin/python" -m metro_mlops.acceptance.v3_acceptance_gate \
  --output-dir "${OUT_DIR}" \
  --contract-summary "${CONTRACT_SUMMARY}" \
  --dataset-summary "${DATASET_SUMMARY}" \
  --training-metrics "${TRAINING_METRICS}" \
  --scoring-summary "${SCORING_SUMMARY}" \
  --stream-summary "${STREAM_SUMMARY}" \
  --drift-summary "${DRIFT_SUMMARY}" \
  --registry-summary "${REGISTRY_SUMMARY}" \
  --root-cause-summary "${ROOT_CAUSE_SUMMARY}" \
  --feedback-loop-summary "${FEEDBACK_LOOP_SUMMARY}" \
  --rollout-summary "${ROLLOUT_SUMMARY}" \
  --threshold-lab-summary "${THRESHOLD_LAB_SUMMARY}" \
  --denoise-summary "${DENOISE_SUMMARY}" \
  --tuning-summary "${TUNING_SUMMARY}" \
  --release-gate-checklist "${RELEASE_GATE_CHECKLIST}" \
  --line-rollout-validation "${LINE_ROLLOUT_VALIDATION}" \
  --budget-summary "${BUDGET_SUMMARY}" \
  | tee "${OUT_DIR}/run.log"

echo "Saved p3-04 artifacts in: ${OUT_DIR}"

