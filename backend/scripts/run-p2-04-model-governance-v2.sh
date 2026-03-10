#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
MODEL_V1_DIR="${1:-}"
MODEL_V2_DIR="${2:-}"
DATASET_DIR="${3:-}"
OPERATOR="${OPERATOR:-codex+billy}"
CANARY_ALERT_RATIO_DELTA_MAX="${CANARY_ALERT_RATIO_DELTA_MAX:-0.05}"
ROLLBACK_VERIFY="${ROLLBACK_VERIFY:-1}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p2-04/${TS}"
REGISTRY_FILE="${OUT_DIR}/model-registry.json"

if [[ -z "${MODEL_V1_DIR}" ]]; then
  MODEL_V1_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-03/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${MODEL_V2_DIR}" ]]; then
  MODEL_V2_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p2-03/*/retrain 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${DATASET_DIR}" ]]; then
  DATASET_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-02/* 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${MODEL_V1_DIR}" || ! -d "${MODEL_V1_DIR}" ]]; then
  echo "ERROR: model v1 dir not found." >&2
  exit 2
fi
if [[ -z "${MODEL_V2_DIR}" || ! -d "${MODEL_V2_DIR}" ]]; then
  echo "ERROR: model v2 dir not found." >&2
  exit 3
fi
if [[ -z "${DATASET_DIR}" || ! -d "${DATASET_DIR}" ]]; then
  echo "ERROR: dataset dir not found." >&2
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

V1_TAG="$(basename "${MODEL_V1_DIR}")"
V2_TAG="$(basename "${MODEL_V2_DIR}")"
V1_VERSION="metro-lstm-ae-v1-${V1_TAG}"
V2_VERSION="metro-lstm-ae-v2-${V2_TAG}"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry init --registry-file "${REGISTRY_FILE}" | tee "${OUT_DIR}/registry-init.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry register \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V1_VERSION}" \
  --artifact-dir "${MODEL_V1_DIR}" \
  --release-note "v1 baseline" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/register-v1.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V1_VERSION}" \
  --to prod \
  --reason "set baseline prod" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v1-prod.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry register \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V2_VERSION}" \
  --artifact-dir "${MODEL_V2_DIR}" \
  --release-note "v2 retrain candidate" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/register-v2.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V2_VERSION}" \
  --to staging \
  --reason "gray canary" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v2-staging.log"

V1_CANARY_DIR="${OUT_DIR}/canary-v1"
V2_CANARY_DIR="${OUT_DIR}/canary-v2"
mkdir -p "${V1_CANARY_DIR}" "${V2_CANARY_DIR}"

"${VENV_DIR}/bin/python" -m metro_mlops.flink.simulate_stream_scoring \
  --dataset-dir "${DATASET_DIR}" \
  --model-dir "${MODEL_V1_DIR}" \
  --output-dir "${V1_CANARY_DIR}" \
  --split valid \
  --emit-interval-ms 0 \
  | tee "${OUT_DIR}/canary-v1.log"

"${VENV_DIR}/bin/python" -m metro_mlops.flink.simulate_stream_scoring \
  --dataset-dir "${DATASET_DIR}" \
  --model-dir "${MODEL_V2_DIR}" \
  --output-dir "${V2_CANARY_DIR}" \
  --split valid \
  --emit-interval-ms 0 \
  | tee "${OUT_DIR}/canary-v2.log"

"${VENV_DIR}/bin/python" - "${V1_CANARY_DIR}/stream-summary.json" "${V2_CANARY_DIR}/stream-summary.json" "${CANARY_ALERT_RATIO_DELTA_MAX}" "${REGISTRY_FILE}" "${V1_VERSION}" "${V2_VERSION}" "${OUT_DIR}" "${OPERATOR}" "${ROLLBACK_VERIFY}" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

v1_summary = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
v2_summary = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
max_delta = float(sys.argv[3])
registry = Path(sys.argv[4])
v1 = sys.argv[5]
v2 = sys.argv[6]
out_dir = Path(sys.argv[7])
operator = sys.argv[8]
rollback_verify = sys.argv[9] == "1"

v1_ratio = v1_summary.get("alert_window_count", 0) / max(v1_summary.get("window_count", 1), 1)
v2_ratio = v2_summary.get("alert_window_count", 0) / max(v2_summary.get("window_count", 1), 1)
ratio_delta = abs(v2_ratio - v1_ratio)
latency_p95 = float(v2_summary.get("latency_p95_ms", 0.0))

canary_pass = bool(ratio_delta <= max_delta and latency_p95 <= 60000)

py = sys.executable

steps = []
if canary_pass:
    steps.append({"action": "promote_v2_prod", "status": "done"})
    subprocess.run(
        [
            py,
            "-m",
            "metro_mlops.registry.model_registry",
            "promote",
            "--registry-file",
            str(registry),
            "--version",
            v2,
            "--to",
            "prod",
            "--reason",
            "canary gate pass",
            "--operator",
            operator,
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    if rollback_verify:
        subprocess.run(
            [
                py,
                "-m",
                "metro_mlops.registry.model_registry",
                "rollback",
                "--registry-file",
                str(registry),
                "--to-version",
                v1,
                "--reason",
                "rollback drill",
                "--operator",
                operator,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [
                py,
                "-m",
                "metro_mlops.registry.model_registry",
                "promote",
                "--registry-file",
                str(registry),
                "--version",
                v2,
                "--to",
                "prod",
                "--reason",
                "restore v2 after rollback drill",
                "--operator",
                operator,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        steps.append({"action": "rollback_drill", "status": "done"})
else:
    steps.append({"action": "promote_v2_prod", "status": "blocked"})

resolved = subprocess.run(
    [
        py,
        "-m",
        "metro_mlops.registry.model_registry",
        "resolve",
        "--registry-file",
        str(registry),
        "--stage",
        "prod",
    ],
    check=True,
    capture_output=True,
    text=True,
)

resolved_prod = json.loads(resolved.stdout)

checklist = {
    "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    "canary_gate": {
        "baseline_alert_ratio": v1_ratio,
        "candidate_alert_ratio": v2_ratio,
        "alert_ratio_delta": ratio_delta,
        "alert_ratio_delta_max": max_delta,
        "candidate_latency_p95_ms": latency_p95,
        "latency_p95_sla_ms": 60000,
        "pass": canary_pass,
    },
    "steps": steps,
    "prod_after_flow": {
        "version": resolved_prod.get("version", ""),
        "artifact_dir": resolved_prod.get("artifact_dir", ""),
    },
}

(out_dir / "release-gate-checklist.json").write_text(json.dumps(checklist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(out_dir / "resolved-prod.json").write_text(json.dumps(resolved_prod, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

registry_obj = json.loads(Path(registry).read_text(encoding="utf-8"))
summary = {
    "timestamp": checklist["timestamp"],
    "registry_file": str(registry),
    "model_count": len(registry_obj.get("models", [])),
    "audit_count": len(registry_obj.get("audit", [])),
    "canary_pass": canary_pass,
    "prod_version": resolved_prod.get("version", ""),
    "rollback_verify": rollback_verify,
}
(out_dir / "registry-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
PY

echo "Saved p2-04 artifacts in: ${OUT_DIR}"
