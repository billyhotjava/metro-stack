#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DTS_STACK_ROOT="${DTS_STACK_ROOT:-/opt/prod/dts/rdc/dts-stack}"
PACK_ZIP="${1:-}"

if [[ -z "${PACK_ZIP}" ]]; then
  PACK_ZIP="$("${ROOT_DIR}/scripts/build-metro-pack.sh")"
fi

if [[ ! -f "${PACK_ZIP}" ]]; then
  echo "ERROR: pack zip not found: ${PACK_ZIP}" >&2
  exit 2
fi

if command -v go >/dev/null 2>&1; then
  cd "${DTS_STACK_ROOT}/source/dts-bootstrap"
  exec go run . pack validate --file "${PACK_ZIP}"
fi

python3 - <<'PY' "${PACK_ZIP}"
import hashlib
import json
import sys
import zipfile

CURRENT_PLATFORM = "2.5.0"


def parse_version(value: str) -> list[int]:
    parts = []
    for item in str(value or "").strip().split("."):
        try:
            parts.append(int(item))
        except ValueError:
            parts.append(0)
    return parts


def compare_version(left: str, right: str) -> int:
    lp = parse_version(left)
    rp = parse_version(right)
    size = max(len(lp), len(rp))
    lp += [0] * (size - len(lp))
    rp += [0] * (size - len(rp))
    for lv, rv in zip(lp, rp):
        if lv < rv:
            return -1
        if lv > rv:
            return 1
    return 0


pack_zip = sys.argv[1]
with zipfile.ZipFile(pack_zip, "r") as zf:
    entries = {item.filename: zf.read(item.filename) for item in zf.infolist() if not item.is_dir()}
    if "pack-manifest.json" not in entries:
        raise SystemExit("pack-manifest.json not found")

    manifest = json.loads(entries["pack-manifest.json"].decode("utf-8"))
    for field in ("id", "name", "version"):
        if not str(manifest.get(field, "")).strip():
            raise SystemExit(f"pack-manifest.json missing {field}")

    min_platform = str(manifest.get("minPlatformVersion", "")).strip()
    if min_platform and compare_version(CURRENT_PLATFORM, min_platform) < 0:
        raise SystemExit(f"minPlatformVersion {min_platform} is incompatible with current {CURRENT_PLATFORM}")

    required = []
    ontology = manifest.get("ontology") or {}
    required.extend(
        [
            ontology.get("objectTypes", ""),
            ontology.get("linkTypes", ""),
            ontology.get("actionTypes", ""),
            manifest.get("menus", ""),
        ]
    )
    for item in required:
        item = str(item or "").strip()
        if item and item not in entries:
            raise SystemExit(f"required entry missing: {item}")

    if "checksum.sha256" not in entries:
        raise SystemExit("checksum.sha256 not found")

    for raw_line in entries["checksum.sha256"].decode("utf-8").strip().splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            raise SystemExit(f"invalid checksum line: {line}")
        expected, target = parts
        target = target.removeprefix("./")
        payload = entries.get(target)
        if payload is None:
            raise SystemExit(f"checksum target missing: {target}")
        actual = hashlib.sha256(payload).hexdigest()
        if actual.lower() != expected.lower():
            raise SystemExit(f"checksum mismatch for {target}")

    print(f'Pack "{manifest["id"]}" v{manifest["version"]} is valid (python fallback)')
PY
