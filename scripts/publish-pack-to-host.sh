#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${DTS_EXTERNAL_PACKS_DIR:-/opt/dts/packs}"
PACK_ZIP="$("${ROOT_DIR}/scripts/build-metro-pack.sh" "${ROOT_DIR}/dist/metro-pack.zip")"

"${ROOT_DIR}/scripts/validate-pack.sh" "${PACK_ZIP}"

mkdir -p "${TARGET_DIR}"
cp "${PACK_ZIP}" "${TARGET_DIR}/metro-pack.zip"

echo "Published: ${TARGET_DIR}/metro-pack.zip"
echo "Install request body:"
echo "{\"source\":\"${TARGET_DIR}/metro-pack.zip\"}"
