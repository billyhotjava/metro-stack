#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
DATASET_DIR="${1:-}"
SPLIT="${SPLIT:-all}"
WINDOW_ID_START="${WINDOW_ID_START:-}"
WINDOW_ID_END="${WINDOW_ID_END:-}"
MASTER="${MASTER:-local[*]}"
SHUFFLE_PARTITIONS="${SHUFFLE_PARTITIONS:-32}"
DRIVER_MEMORY="${DRIVER_MEMORY:-2g}"
EXECUTOR_MEMORY="${EXECUTOR_MEMORY:-2g}"
EXECUTOR_CORES="${EXECUTOR_CORES:-2}"

TRIGGER_TRAIN="${TRIGGER_TRAIN:-1}"
TRAIN_EPOCHS="${TRAIN_EPOCHS:-1}"
TRAIN_BATCH_SIZE="${TRAIN_BATCH_SIZE:-64}"
TRAIN_HIDDEN_SIZE="${TRAIN_HIDDEN_SIZE:-64}"
TRAIN_LATENT_SIZE="${TRAIN_LATENT_SIZE:-16}"
TRAIN_NUM_LAYERS="${TRAIN_NUM_LAYERS:-1}"
TRAIN_BIDIRECTIONAL="${TRAIN_BIDIRECTIONAL:-0}"
TRAIN_LR="${TRAIN_LR:-0.001}"
TRAIN_WEIGHT_DECAY="${TRAIN_WEIGHT_DECAY:-0.00001}"
TRAIN_PATIENCE="${TRAIN_PATIENCE:-3}"
TRAIN_THRESHOLD_QUANTILE="${TRAIN_THRESHOLD_QUANTILE:-0.995}"
TRAIN_SEED="${TRAIN_SEED:-20260220}"

TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-01/${TS}"
SPARK_OUT="${OUT_DIR}/spark"
TRAIN_OUT="${OUT_DIR}/train"

if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found. pass as first arg." >&2
  exit 2
fi

mkdir -p "${OUT_DIR}"

VENV_DIR="${METRO_VENV_DIR:-/tmp/metro_mlops_venv}"
if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${METRO_SOURCE_ROOT}:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1

SPARK_CMD=(
  "${VENV_DIR}/bin/python" -m metro_mlops.spark.build_training_layers
  --dataset-dir "${DATASET_DIR}"
  --output-dir "${SPARK_OUT}"
  --split "${SPLIT}"
  --master "${MASTER}"
  --shuffle-partitions "${SHUFFLE_PARTITIONS}"
  --driver-memory "${DRIVER_MEMORY}"
  --executor-memory "${EXECUTOR_MEMORY}"
  --executor-cores "${EXECUTOR_CORES}"
)

if [[ -n "${WINDOW_ID_START}" ]]; then
  SPARK_CMD+=(--window-id-start "${WINDOW_ID_START}")
fi
if [[ -n "${WINDOW_ID_END}" ]]; then
  SPARK_CMD+=(--window-id-end "${WINDOW_ID_END}")
fi

"${SPARK_CMD[@]}" | tee "${OUT_DIR}/spark-run.log"

if [[ "${TRIGGER_TRAIN}" == "1" ]]; then
  mkdir -p "${TRAIN_OUT}"
  TRAIN_CMD=(
    "${VENV_DIR}/bin/python" -m metro_mlops.training.train_lstm_ae
    --dataset-dir "${SPARK_OUT}/dataset-export"
    --output-dir "${TRAIN_OUT}"
    --epochs "${TRAIN_EPOCHS}"
    --batch-size "${TRAIN_BATCH_SIZE}"
    --hidden-size "${TRAIN_HIDDEN_SIZE}"
    --latent-size "${TRAIN_LATENT_SIZE}"
    --num-layers "${TRAIN_NUM_LAYERS}"
    --lr "${TRAIN_LR}"
    --weight-decay "${TRAIN_WEIGHT_DECAY}"
    --patience "${TRAIN_PATIENCE}"
    --threshold-quantile "${TRAIN_THRESHOLD_QUANTILE}"
    --seed "${TRAIN_SEED}"
  )
  if [[ "${TRAIN_BIDIRECTIONAL}" == "1" ]]; then
    TRAIN_CMD+=(--bidirectional)
  fi
  "${TRAIN_CMD[@]}" | tee "${OUT_DIR}/train-run.log"
fi

"${VENV_DIR}/bin/python" - "${OUT_DIR}" "${TRIGGER_TRAIN}" <<'PY'
import json
import sys
from pathlib import Path

out_dir = Path(sys.argv[1])
trigger_train = sys.argv[2] == "1"
spark_summary_path = out_dir / "spark" / "spark-job-summary.json"
pipeline = {
    "timestamp": None,
    "pipeline": "p2-01-spark-batch-v2",
    "output_dir": str(out_dir),
    "spark_summary": str(spark_summary_path),
    "train_triggered": trigger_train,
}
if spark_summary_path.exists():
    spark_summary = json.loads(spark_summary_path.read_text(encoding="utf-8"))
    pipeline["timestamp"] = spark_summary.get("timestamp")
    pipeline["spark_window_count"] = spark_summary.get("window_count")
    pipeline["spark_gold_row_count"] = spark_summary.get("gold_row_count")
if trigger_train:
    train_metrics_path = out_dir / "train" / "training-metrics.json"
    pipeline["train_metrics"] = str(train_metrics_path)
    if train_metrics_path.exists():
        train_metrics = json.loads(train_metrics_path.read_text(encoding="utf-8"))
        pipeline["train_best_valid_loss"] = train_metrics.get("best_valid_loss")
        pipeline["train_threshold"] = train_metrics.get("threshold")
with (out_dir / "pipeline-summary.json").open("w", encoding="utf-8") as fp:
    json.dump(pipeline, fp, ensure_ascii=False, indent=2)
    fp.write("\n")
print(json.dumps(pipeline, ensure_ascii=False, indent=2))
PY

echo "Saved p2-01 artifacts in: ${OUT_DIR}"
