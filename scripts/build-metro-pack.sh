#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACK_DIR="${ROOT_DIR}/pack"
OUT_FILE="${1:-${ROOT_DIR}/dist/metro-pack.zip}"
BACKEND_URL="${METRO_PACK_BACKEND_URL:-http://metro-pack-backend:8080}"
FRONTEND_URL="${METRO_PACK_FRONTEND_URL:-http://metro-pack-frontend}"

if [[ "$OUT_FILE" != /* ]]; then
  OUT_FILE="${ROOT_DIR}/${OUT_FILE}"
fi

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

cp -R "${PACK_DIR}/." "${WORK_DIR}/"
python3 - <<'PY' "${WORK_DIR}/pack-manifest.json" "${BACKEND_URL}" "${FRONTEND_URL}"
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
backend_url = sys.argv[2].rstrip("/")
frontend_url = sys.argv[3].rstrip("/")
payload = json.loads(manifest_path.read_text(encoding="utf-8"))
for skill in payload.get("skills", []):
    if skill.get("toolType") == "rpc":
        skill["endpoint"] = f"{backend_url}/api/skill/execute"
frontend = payload.get("frontend") or {}
frontend["remoteEntryUrl"] = f"{frontend_url}/remoteEntry.js"
payload["frontend"] = frontend
manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
(cd "${WORK_DIR}" && find . -type f ! -name 'checksum.sha256' -print0 | sort -z | xargs -0 sha256sum > checksum.sha256)
(cd "${WORK_DIR}" && zip -qr metro-pack.zip .)

mkdir -p "$(dirname "${OUT_FILE}")"
cp "${WORK_DIR}/metro-pack.zip" "${OUT_FILE}"
echo "${OUT_FILE}"
