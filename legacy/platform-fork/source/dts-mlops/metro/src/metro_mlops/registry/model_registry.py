#!/usr/bin/env python3
"""Simple file-based model registry for release and rollback flow."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def default_registry() -> dict[str, Any]:
    return {"models": [], "audit": []}


def load_registry(path: Path) -> dict[str, Any]:
    if not path.exists():
        return default_registry()
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if "models" not in data or "audit" not in data:
        raise ValueError("Invalid registry format")
    return data


def save_registry(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def find_model(data: dict[str, Any], version: str) -> dict[str, Any] | None:
    for model in data["models"]:
        if model["version"] == version:
            return model
    return None


def read_metrics_snapshot(metrics_file: Path) -> dict[str, Any]:
    if not metrics_file.exists():
        return {"metrics_file": str(metrics_file), "exists": False}
    with metrics_file.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    keep = [
        "best_valid_loss",
        "threshold",
        "feature_count",
        "train_windows",
        "valid_windows",
        "timestamp",
    ]
    return {"metrics_file": str(metrics_file), "exists": True, **{k: raw.get(k) for k in keep}}


def append_audit(
    data: dict[str, Any],
    *,
    action: str,
    version: str,
    operator: str,
    reason: str | None = None,
    to_stage: str | None = None,
) -> None:
    data["audit"].append(
        {
            "timestamp": now_utc(),
            "action": action,
            "version": version,
            "to_stage": to_stage,
            "operator": operator,
            "reason": reason,
        }
    )


def model_of_stage(data: dict[str, Any], stage: str) -> dict[str, Any] | None:
    for model in data["models"]:
        if model["status"] == stage:
            return model
    return None


def cmd_init(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    save_registry(args.registry_file, data)
    print(json.dumps({"registry_file": str(args.registry_file), "model_count": len(data["models"])}, ensure_ascii=False))
    return 0


def cmd_register(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    if find_model(data, args.version) is not None:
        raise SystemExit(f"version already exists: {args.version}")

    artifact_dir = Path(args.artifact_dir)
    if not (artifact_dir / "model.pt").exists():
        raise SystemExit(f"artifact missing model.pt: {artifact_dir}")

    metrics_file = Path(args.metrics_file) if args.metrics_file else artifact_dir / "training-metrics.json"
    model = {
        "version": args.version,
        "artifact_dir": str(artifact_dir),
        "status": "draft",
        "created_at": now_utc(),
        "updated_at": now_utc(),
        "metrics_snapshot": read_metrics_snapshot(metrics_file),
        "release_note": args.release_note,
    }
    data["models"].append(model)
    append_audit(
        data,
        action="register",
        version=args.version,
        operator=args.operator,
        reason=args.release_note,
        to_stage="draft",
    )
    save_registry(args.registry_file, data)
    print(json.dumps(model, ensure_ascii=False, indent=2))
    return 0


def cmd_promote(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    model = find_model(data, args.version)
    if model is None:
        raise SystemExit(f"version not found: {args.version}")

    current = model_of_stage(data, args.to)
    if current is not None and current["version"] != args.version:
        current["status"] = "archived"
        current["updated_at"] = now_utc()

    model["status"] = args.to
    model["updated_at"] = now_utc()

    append_audit(
        data,
        action="promote",
        version=args.version,
        operator=args.operator,
        reason=args.reason,
        to_stage=args.to,
    )
    save_registry(args.registry_file, data)
    print(json.dumps(model, ensure_ascii=False, indent=2))
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    target = find_model(data, args.to_version)
    if target is None:
        raise SystemExit(f"target version not found: {args.to_version}")

    current_prod = model_of_stage(data, "prod")
    if current_prod is not None and current_prod["version"] != args.to_version:
        current_prod["status"] = "archived"
        current_prod["updated_at"] = now_utc()

    target["status"] = "prod"
    target["updated_at"] = now_utc()

    append_audit(
        data,
        action="rollback",
        version=args.to_version,
        operator=args.operator,
        reason=args.reason,
        to_stage="prod",
    )
    save_registry(args.registry_file, data)
    print(json.dumps(target, ensure_ascii=False, indent=2))
    return 0


def cmd_resolve(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    model = model_of_stage(data, args.stage)
    if model is None:
        raise SystemExit(f"no model in stage: {args.stage}")
    if args.field:
        value = model.get(args.field)
        if value is None:
            raise SystemExit(f"field not found in model: {args.field}")
        print(value)
        return 0
    print(json.dumps(model, ensure_ascii=False, indent=2))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    data = load_registry(args.registry_file)
    models = sorted(data["models"], key=lambda x: x.get("updated_at", ""), reverse=True)
    print(json.dumps({"models": models, "audit_count": len(data["audit"])}, ensure_ascii=False, indent=2))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Model registry CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--registry-file", type=Path, required=True)
    p_init.set_defaults(func=cmd_init)

    p_register = sub.add_parser("register")
    p_register.add_argument("--registry-file", type=Path, required=True)
    p_register.add_argument("--version", required=True)
    p_register.add_argument("--artifact-dir", required=True)
    p_register.add_argument("--metrics-file", default="")
    p_register.add_argument("--release-note", default="")
    p_register.add_argument("--operator", default="codex")
    p_register.set_defaults(func=cmd_register)

    p_promote = sub.add_parser("promote")
    p_promote.add_argument("--registry-file", type=Path, required=True)
    p_promote.add_argument("--version", required=True)
    p_promote.add_argument("--to", choices=["staging", "prod"], required=True)
    p_promote.add_argument("--reason", default="")
    p_promote.add_argument("--operator", default="codex")
    p_promote.set_defaults(func=cmd_promote)

    p_rollback = sub.add_parser("rollback")
    p_rollback.add_argument("--registry-file", type=Path, required=True)
    p_rollback.add_argument("--to-version", required=True)
    p_rollback.add_argument("--reason", default="manual rollback")
    p_rollback.add_argument("--operator", default="codex")
    p_rollback.set_defaults(func=cmd_rollback)

    p_resolve = sub.add_parser("resolve")
    p_resolve.add_argument("--registry-file", type=Path, required=True)
    p_resolve.add_argument("--stage", choices=["draft", "staging", "prod"], default="prod")
    p_resolve.add_argument("--field", default="")
    p_resolve.set_defaults(func=cmd_resolve)

    p_list = sub.add_parser("list")
    p_list.add_argument("--registry-file", type=Path, required=True)
    p_list.set_defaults(func=cmd_list)

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

