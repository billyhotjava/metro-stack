#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
DATA_DIR="${1:-/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708}"
RAW_DIR="${ROOT_DIR}/worklog/v3.0.1/MLops/metro/raw"
TS="$(date +%Y%m%dT%H%M%S)"
JSON_OUT="${RAW_DIR}/contract-validation-${TS}.json"
FIELD_MAP_OUT="${RAW_DIR}/contract-field-map-${TS}.json"
SCHEMA_OUT="${RAW_DIR}/contract-schema-${TS}.json"

mkdir -p "${RAW_DIR}"

if python3 - <<'PY' >/dev/null 2>&1
import xlrd
print(xlrd.__version__)
PY
then
  PYTHON_BIN="python3"
else
  VENV_DIR="/tmp/metro_p001_venv"
  if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    python3 -m venv "${VENV_DIR}"
  fi
  "${VENV_DIR}/bin/pip" install -q -r "${ROOT_DIR}/source/dts-mlops/metro/requirements.txt"
  PYTHON_BIN="${VENV_DIR}/bin/python"
fi

export PYTHONPATH="${ROOT_DIR}/source/dts-mlops/metro/src:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1
"${PYTHON_BIN}" -m metro_mlops.contracts.validate_xls_contract \
  --data-dir "${DATA_DIR}" \
  --json-out "${JSON_OUT}" \
  --field-map-out "${FIELD_MAP_OUT}" \
  --schema-out "${SCHEMA_OUT}"

echo "Saved: ${JSON_OUT}"
echo "Saved: ${FIELD_MAP_OUT}"
echo "Saved: ${SCHEMA_OUT}"
