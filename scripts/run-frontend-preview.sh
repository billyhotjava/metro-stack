#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}/frontend"

if [[ ! -d node_modules ]]; then
  npm install
fi

npm run build
exec npm run preview -- --host 0.0.0.0 --port "${METRO_PACK_FRONTEND_PORT:-4173}"
