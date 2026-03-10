#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${METRO_PACK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
BACKEND_ROOT="${METRO_BACKEND_ROOT:-${ROOT_DIR}/backend}"
METRO_SOURCE_ROOT="${METRO_SOURCE_ROOT:-${BACKEND_ROOT}/src}"
ARTIFACT_ROOT="${METRO_ARTIFACT_ROOT:-${ROOT_DIR}/runtime/artifacts}"
MODEL_V1_DIR="${1:-}"
MODEL_V2_DIR="${2:-}"
TS="$(date +%Y%m%dT%H%M%S)"
OUT_DIR="${ARTIFACT_ROOT}/p1-03/${TS}"
REGISTRY_FILE="${OUT_DIR}/model-registry.json"
OPERATOR="${OPERATOR:-codex+billy}"

if [[ -z "${MODEL_V1_DIR}" ]]; then
  MODEL_V1_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p0-03/* 2>/dev/null | head -n 1 || true)"
fi
if [[ -z "${MODEL_V2_DIR}" ]]; then
  MODEL_V2_DIR="$(ls -1dt "${ARTIFACT_ROOT}"/p1-01/*/train 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${MODEL_V1_DIR}" || ! -d "${MODEL_V1_DIR}" ]]; then
  echo "ERROR: model v1 dir not found. pass as first arg." >&2
  exit 2
fi
if [[ -z "${MODEL_V2_DIR}" || ! -d "${MODEL_V2_DIR}" ]]; then
  echo "ERROR: model v2 dir not found. pass as second arg." >&2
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

V1_TAG="$(basename "${MODEL_V1_DIR}")"
V2_PARENT="$(dirname "${MODEL_V2_DIR}")"
V2_TAG="$(basename "${V2_PARENT}")"
V1_VERSION="metro-lstm-ae-${V1_TAG}"
V2_VERSION="metro-lstm-ae-${V2_TAG}"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry init \
  --registry-file "${REGISTRY_FILE}" | tee "${OUT_DIR}/registry-init.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry register \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V1_VERSION}" \
  --artifact-dir "${MODEL_V1_DIR}" \
  --release-note "baseline v1" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/register-v1.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V1_VERSION}" \
  --to staging \
  --reason "staging rollout v1" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v1-staging.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V1_VERSION}" \
  --to prod \
  --reason "prod rollout v1" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v1-prod.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry register \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V2_VERSION}" \
  --artifact-dir "${MODEL_V2_DIR}" \
  --release-note "candidate v2 from spark pipeline" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/register-v2.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V2_VERSION}" \
  --to staging \
  --reason "staging rollout v2" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v2-staging.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry promote \
  --registry-file "${REGISTRY_FILE}" \
  --version "${V2_VERSION}" \
  --to prod \
  --reason "prod rollout v2" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/promote-v2-prod.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry rollback \
  --registry-file "${REGISTRY_FILE}" \
  --to-version "${V1_VERSION}" \
  --reason "rollback verification in p1-03 baseline" \
  --operator "${OPERATOR}" | tee "${OUT_DIR}/rollback-to-v1.log"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry resolve \
  --registry-file "${REGISTRY_FILE}" \
  --stage prod > "${OUT_DIR}/resolved-prod.json"

"${VENV_DIR}/bin/python" -m metro_mlops.registry.model_registry list \
  --registry-file "${REGISTRY_FILE}" > "${OUT_DIR}/registry-list.json"

"${VENV_DIR}/bin/python" - "${REGISTRY_FILE}" "${OUT_DIR}" "${V1_VERSION}" "${V2_VERSION}" <<'PY'
import json
import sys
from pathlib import Path

registry_file = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
v1 = sys.argv[3]
v2 = sys.argv[4]

registry = json.loads(registry_file.read_text(encoding="utf-8"))
prod = next((m for m in registry["models"] if m["status"] == "prod"), None)
summary = {
    "timestamp": None,
    "registry_file": str(registry_file),
    "versions": {"v1": v1, "v2": v2},
    "model_count": len(registry["models"]),
    "audit_count": len(registry["audit"]),
    "prod_version_after_rollback": prod["version"] if prod else None,
    "resolved_prod_file": str(out_dir / "resolved-prod.json"),
}
if registry["audit"]:
    summary["timestamp"] = registry["audit"][-1]["timestamp"]
with (out_dir / "registry-summary.json").open("w", encoding="utf-8") as fp:
    json.dump(summary, fp, ensure_ascii=False, indent=2)
    fp.write("\n")
print(json.dumps(summary, ensure_ascii=False, indent=2))
PY

echo "Saved p1-03 artifacts in: ${OUT_DIR}"

