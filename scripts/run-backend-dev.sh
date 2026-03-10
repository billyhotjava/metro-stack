#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${METRO_PACK_VENV_DIR:-${ROOT_DIR}/.venv}"

python3 -m venv "${VENV_DIR}"
. "${VENV_DIR}/bin/activate"

python -m pip install --upgrade pip >/dev/null
python -m pip install -r "${ROOT_DIR}/backend/requirements-app.txt"

if [[ "${INSTALL_ML_DEPS:-0}" == "1" ]]; then
  python -m pip install -r "${ROOT_DIR}/backend/requirements-ml.txt"
fi

export METRO_PACK_ROOT="${ROOT_DIR}"
export METRO_BACKEND_ROOT="${ROOT_DIR}/backend"
export METRO_SOURCE_ROOT="${ROOT_DIR}/backend/src"
export METRO_RUNTIME_DIR="${ROOT_DIR}/runtime"
export METRO_ARTIFACT_ROOT="${ROOT_DIR}/runtime/artifacts"
export METRO_THIRD_PARTY_DIR="${ROOT_DIR}/runtime/metro"
export METRO_PACK_ALLOW_TASK_EXECUTION="${METRO_PACK_ALLOW_TASK_EXECUTION:-0}"
export METRO_PACK_REQUIRE_TRUSTED_HEADERS="${METRO_PACK_REQUIRE_TRUSTED_HEADERS:-0}"

exec uvicorn metro_pack_service.main:app --app-dir "${ROOT_DIR}/backend/src" --host 0.0.0.0 --port "${METRO_PACK_BACKEND_PORT:-8080}"
