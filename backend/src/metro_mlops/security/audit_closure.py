#!/usr/bin/env python3
"""Security compliance and audit closure baseline generator."""

from __future__ import annotations

import argparse
import json
import stat
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Security/compliance/audit closure")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--registry-file", default="")
    parser.add_argument("--orchestration-events", default="")
    parser.add_argument("--threshold-strategy", default="")
    parser.add_argument("--replay-summary", default="")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report-month", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def field_classification(name: str) -> tuple[str, str]:
    n = name.lower()
    high = ["imei", "imsi", "idcard", "name", "phone", "email", "user"]
    medium = ["ip", "mac", "station", "line", "operator", "device"]
    if any(k in n for k in high):
        return "high", "hash"
    if any(k in n for k in medium):
        return "medium", "partial_mask"
    return "low", "none"


def mode_string(path: Path) -> str:
    m = path.stat().st_mode
    return stat.filemode(m)


def permission_record(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False}
    m = path.stat().st_mode
    world_w = bool(m & stat.S_IWOTH)
    world_r = bool(m & stat.S_IROTH)
    return {
        "path": str(path),
        "exists": True,
        "mode": mode_string(path),
        "world_readable": world_r,
        "world_writable": world_w,
        "owner_uid": path.stat().st_uid,
        "owner_gid": path.stat().st_gid,
    }


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset_dir = Path(args.dataset_dir)
    selected_features_file = dataset_dir / "selected-features.txt"
    features = [x.strip() for x in selected_features_file.read_text(encoding="utf-8").splitlines() if x.strip()]

    sensitive_inventory = []
    for name in ["TIME_POINT", "start_time", "end_time", "model_version", *features]:
        level, mask = field_classification(name)
        sensitive_inventory.append({"field": name, "sensitivity": level, "mask_strategy": mask})

    with (output_dir / "sensitive-field-inventory.json").open("w", encoding="utf-8") as fp:
        json.dump(sensitive_inventory, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    role_matrix = [
        {"role": "rd", "can_train": True, "can_release": False, "can_rollback": False, "can_view_sensitive": False},
        {"role": "ops", "can_train": False, "can_release": True, "can_rollback": True, "can_view_sensitive": False},
        {"role": "audit", "can_train": False, "can_release": False, "can_rollback": False, "can_view_sensitive": True},
    ]
    with (output_dir / "role-permission-matrix.json").open("w", encoding="utf-8") as fp:
        json.dump(role_matrix, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    events: list[dict[str, Any]] = []

    if args.registry_file and Path(args.registry_file).exists():
        reg = load_json(Path(args.registry_file))
        for item in reg.get("audit", []):
            events.append(
                {
                    "timestamp": item.get("timestamp", now_utc()),
                    "event_type": f"registry_{item.get('action', 'unknown')}",
                    "source": "registry",
                    "operator": item.get("operator", ""),
                    "model_version": item.get("version", ""),
                    "requestId": "",
                    "executionId": "",
                    "detail": item,
                }
            )

    if args.orchestration_events and Path(args.orchestration_events).exists():
        for item in load_jsonl(Path(args.orchestration_events)):
            events.append(
                {
                    "timestamp": item.get("timestamp", now_utc()),
                    "event_type": str(item.get("event", "task_event")),
                    "source": "orchestration",
                    "operator": "system",
                    "model_version": item.get("modelVersion", ""),
                    "requestId": item.get("requestId", ""),
                    "executionId": item.get("executionId", ""),
                    "detail": {
                        "task": item.get("task", ""),
                        "attempt": item.get("attempt", 0),
                        "errorClass": item.get("errorClass", ""),
                    },
                }
            )

    if args.threshold_strategy and Path(args.threshold_strategy).exists():
        t = load_json(Path(args.threshold_strategy))
        events.append(
            {
                "timestamp": now_utc(),
                "event_type": "threshold_strategy_selected",
                "source": "thresholds",
                "operator": "system",
                "model_version": "",
                "requestId": "",
                "executionId": "",
                "detail": t,
            }
        )

    if args.replay_summary and Path(args.replay_summary).exists():
        r = load_json(Path(args.replay_summary))
        events.append(
            {
                "timestamp": r.get("timestamp", now_utc()),
                "event_type": "replay_idempotency_check",
                "source": "reliability",
                "operator": "system",
                "model_version": "",
                "requestId": "",
                "executionId": "",
                "detail": r,
            }
        )

    events.sort(key=lambda x: str(x.get("timestamp", "")))
    with (output_dir / "audit-events-normalized.jsonl").open("w", encoding="utf-8") as fp:
        for e in events:
            fp.write(json.dumps(e, ensure_ascii=False))
            fp.write("\n")

    event_types = Counter(e["event_type"] for e in events)
    sources = Counter(e["source"] for e in events)

    permissions = [
        permission_record(dataset_dir),
        permission_record(selected_features_file),
    ]
    if args.registry_file:
        permissions.append(permission_record(Path(args.registry_file)))
    if args.orchestration_events:
        permissions.append(permission_record(Path(args.orchestration_events)))
    if args.threshold_strategy:
        permissions.append(permission_record(Path(args.threshold_strategy)))
    if args.replay_summary:
        permissions.append(permission_record(Path(args.replay_summary)))
    with (output_dir / "path-permissions.json").open("w", encoding="utf-8") as fp:
        json.dump(permissions, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    has_register_or_release = any(k.startswith("registry_register") or k.startswith("registry_promote") for k in event_types)
    has_rollback = any(k.startswith("registry_rollback") for k in event_types)
    has_threshold = "threshold_strategy_selected" in event_types
    has_replay = "replay_idempotency_check" in event_types
    has_orchestration = any(k.startswith("task_") for k in event_types)

    key_actions = {
        "register_or_release": has_register_or_release,
        "rollback": has_rollback,
        "threshold_change": has_threshold,
        "replay": has_replay,
        "orchestration_trace": has_orchestration,
    }
    traceability_pass = all(key_actions.values())

    sensitive_fields = [x for x in sensitive_inventory if x["sensitivity"] in ("high", "medium")]
    masking_defined = all(x["mask_strategy"] != "none" for x in sensitive_fields)
    no_world_write = all((not x.get("world_writable", False)) for x in permissions if x.get("exists", False))
    security_pass = bool(masking_defined and no_world_write)

    summary = {
        "timestamp": now_utc(),
        "report_month": args.report_month,
        "dataset_dir": str(dataset_dir),
        "event_count": len(events),
        "event_type_counts": dict(event_types),
        "source_counts": dict(sources),
        "key_actions": key_actions,
        "traceability_pass": traceability_pass,
        "sensitive_field_count": len(sensitive_fields),
        "masking_defined": masking_defined,
        "no_world_write": no_world_write,
        "security_pass": security_pass,
        "overall_pass": bool(traceability_pass and security_pass),
        "outputs": {
            "sensitive_field_inventory": str(output_dir / "sensitive-field-inventory.json"),
            "role_permission_matrix": str(output_dir / "role-permission-matrix.json"),
            "audit_events_normalized": str(output_dir / "audit-events-normalized.jsonl"),
            "path_permissions": str(output_dir / "path-permissions.json"),
        },
    }
    with (output_dir / "security-compliance-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    report = f"""# Monthly Audit Report Template ({args.report_month})

## 1. Scope
- dataset_dir: `{dataset_dir}`
- audit_events: `{output_dir / 'audit-events-normalized.jsonl'}`

## 2. Key Action Traceability
- register_or_release: `{key_actions['register_or_release']}`
- rollback: `{key_actions['rollback']}`
- threshold_change: `{key_actions['threshold_change']}`
- replay: `{key_actions['replay']}`
- orchestration_trace: `{key_actions['orchestration_trace']}`

## 3. Security Controls
- sensitive_field_count: `{len(sensitive_fields)}`
- masking_defined: `{masking_defined}`
- no_world_write: `{no_world_write}`

## 4. Result
- traceability_pass: `{traceability_pass}`
- security_pass: `{security_pass}`
- overall_pass: `{summary['overall_pass']}`
"""
    (output_dir / "monthly-audit-report-template.md").write_text(report, encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
