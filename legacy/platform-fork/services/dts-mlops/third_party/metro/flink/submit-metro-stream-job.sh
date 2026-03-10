#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
SQL_FILE="${1:-${ROOT_DIR}/source/dts-mlops/metro/src/metro_mlops/flink/sql/metro_stream_scoring_template.sql}"
FLINK_HOME="${FLINK_HOME:-/opt/flink}"

if [[ ! -f "${SQL_FILE}" ]]; then
  echo "ERROR: SQL file not found: ${SQL_FILE}" >&2
  exit 2
fi

if [[ ! -x "${FLINK_HOME}/bin/sql-client.sh" ]]; then
  echo "ERROR: flink sql client not found: ${FLINK_HOME}/bin/sql-client.sh" >&2
  exit 3
fi

echo "Submitting Flink SQL job with: ${SQL_FILE}"
"${FLINK_HOME}/bin/sql-client.sh" -f "${SQL_FILE}"

