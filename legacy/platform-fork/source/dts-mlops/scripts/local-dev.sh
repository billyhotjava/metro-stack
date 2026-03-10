#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv-dts-mlops"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  python3 -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/requirements.txt"
"${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"

export PYTHONPATH="${ROOT_DIR}/source/dts-mlops:${ROOT_DIR}/source/dts-mlops/metro/src:${PYTHONPATH:-}"
export DTS_MLOPS_REPO_ROOT="${ROOT_DIR}"
export DTS_MLOPS_RUNTIME_DIR="${ROOT_DIR}/services/dts-mlops/runtime"
export DTS_MLOPS_REQUIRE_TRUSTED_HEADERS="false"

exec "${VENV_DIR}/bin/python" -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
