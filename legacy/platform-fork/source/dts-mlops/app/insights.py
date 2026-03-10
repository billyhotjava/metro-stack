from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Settings
from .task_catalog import TASK_BY_ID, TASK_IDS_BY_STAGE, STAGES, TASKS


def _latest(paths: list[Path]) -> Path | None:
    if not paths:
        return None
    return max(paths, key=lambda p: p.stat().st_mtime)


def _load_json(path: Path | None) -> dict[str, Any] | None:
    if not path or not path.exists() or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _relative_to_repo(settings: Settings, path: Path | None) -> str | None:
    if not path:
        return None
    try:
        return str(path.resolve().relative_to(settings.repo_root.resolve()))
    except Exception:
        return str(path)


def _raw_root(settings: Settings) -> Path:
    return settings.repo_root / "worklog/v3.0.1/MLops/metro/raw"


def task_evidence(settings: Settings, task_id: str) -> dict[str, Any]:
    if task_id not in TASK_BY_ID:
        raise ValueError(f"unknown task_id: {task_id}")
    task = TASK_BY_ID[task_id]
    raw_root = _raw_root(settings)

    if task_id == "P0-01":
        contract_validation = _latest(list(raw_root.glob("contract-validation-*.json")))
        contract_field_map = _latest(list(raw_root.glob("contract-field-map-*.json")))
        contract_schema = _latest(list(raw_root.glob("contract-schema-*.json")))
        files = [path for path in [contract_validation, contract_field_map, contract_schema] if path]
        return {
            "task_id": task_id,
            "raw_dir": None,
            "latest_dir": _relative_to_repo(settings, raw_root),
            "key_files": [_relative_to_repo(settings, path) for path in files],
            "files": [_relative_to_repo(settings, path) for path in sorted(raw_root.glob("contract-*.json"), reverse=True)[:15]],
        }

    base_dir = raw_root / str(task.raw_dir or "")
    if not base_dir.exists() or not base_dir.is_dir():
        return {
            "task_id": task_id,
            "raw_dir": task.raw_dir,
            "latest_dir": None,
            "key_files": [],
            "files": [],
        }

    candidates = [path for path in base_dir.iterdir() if path.is_dir()]
    latest_dir = _latest(candidates)
    if not latest_dir:
        return {
            "task_id": task_id,
            "raw_dir": task.raw_dir,
            "latest_dir": None,
            "key_files": [],
            "files": [],
        }

    all_files = sorted(
        [path for path in latest_dir.rglob("*") if path.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    key_files = [
        path
        for path in all_files
        if (
            path.name.endswith("summary.json")
            or path.name.endswith("metrics.json")
            or path.name.endswith("checklist.json")
            or path.name.endswith("report.md")
        )
    ][:12]

    return {
        "task_id": task_id,
        "raw_dir": task.raw_dir,
        "latest_dir": _relative_to_repo(settings, latest_dir),
        "key_files": [_relative_to_repo(settings, path) for path in key_files],
        "files": [_relative_to_repo(settings, path) for path in all_files[:30]],
    }


def benchmark_snapshot(settings: Settings) -> dict[str, Any]:
    raw_root = _raw_root(settings)

    tuning_summary_path = _latest(list(raw_root.glob("p1-05/*/tuning-summary.json")))
    tuning_summary = _load_json(tuning_summary_path) or {}

    acceptance_path = _latest(list(raw_root.glob("p3-04/*/acceptance-gate-summary.json")))
    acceptance_summary = _load_json(acceptance_path) or {}

    scoring_path = _latest(list(raw_root.glob("p0-04/*/scoring-summary.json")))
    scoring_summary = _load_json(scoring_path) or {}

    stream_path = _latest(list(raw_root.glob("p2-02/*/stream-summary.json")))
    stream_summary = _load_json(stream_path) or {}

    training_path = _latest(list(raw_root.glob("p2-03/*/retrain/training-metrics.json")))
    if not training_path:
        training_path = _latest(list(raw_root.glob("p0-03/*/training-metrics.json")))
    training_metrics = _load_json(training_path) or {}

    target_score = float(tuning_summary.get("target_score", 0.677))
    best_proxy_accuracy = float((tuning_summary.get("best") or {}).get("proxy_accuracy", 0.0))

    return {
        "target_score": target_score,
        "best_proxy_accuracy": best_proxy_accuracy,
        "gap_to_target": best_proxy_accuracy - target_score,
        "best_trial": (tuning_summary.get("best") or {}).get("trial_id"),
        "acceptance_release_recommendation": acceptance_summary.get("release_recommendation"),
        "acceptance_hard_fail": acceptance_summary.get("hard_fail"),
        "latest_scoring_event_count": scoring_summary.get("event_count"),
        "latest_stream_threshold_updates": stream_summary.get("threshold_update_count"),
        "latest_training_valid_loss": training_metrics.get("best_valid_loss"),
        "latest_training_threshold": training_metrics.get("threshold"),
        "sources": {
            "tuning_summary": _relative_to_repo(settings, tuning_summary_path),
            "acceptance_summary": _relative_to_repo(settings, acceptance_path),
            "scoring_summary": _relative_to_repo(settings, scoring_path),
            "stream_summary": _relative_to_repo(settings, stream_path),
            "training_metrics": _relative_to_repo(settings, training_path),
        },
    }


def stage_overview(settings: Settings, task_rows: list[dict[str, Any]], run_stage_summary: dict[str, dict[str, Any]]) -> dict[str, Any]:
    grouped_tasks: dict[str, list[dict[str, Any]]] = {stage: [] for stage in STAGES}
    for row in task_rows:
        stage = str(row.get("stage", ""))
        if stage in grouped_tasks:
            grouped_tasks[stage].append(row)

    stages: list[dict[str, Any]] = []
    for stage in STAGES:
        tasks = grouped_tasks.get(stage, [])
        run_summary = run_stage_summary.get(stage, {})
        stages.append(
            {
                "stage": stage,
                "task_ids": TASK_IDS_BY_STAGE.get(stage, []),
                "task_count": len(tasks),
                "latest_task_status": {
                    "succeeded": sum(1 for item in tasks if item.get("latest_status") == "succeeded"),
                    "failed": sum(1 for item in tasks if item.get("latest_status") == "failed"),
                    "running": sum(1 for item in tasks if item.get("latest_status") == "running"),
                    "queued": sum(1 for item in tasks if item.get("latest_status") == "queued"),
                    "empty": sum(1 for item in tasks if not item.get("latest_status")),
                },
                "run_history_status": {
                    "total": run_summary.get("total", 0),
                    "succeeded": run_summary.get("succeeded", 0),
                    "failed": run_summary.get("failed", 0),
                    "running": run_summary.get("running", 0),
                    "queued": run_summary.get("queued", 0),
                },
            }
        )

    return {
        "stages": stages,
        "raw_root": _relative_to_repo(settings, _raw_root(settings)),
    }


def dependency_graph() -> dict[str, Any]:
    nodes = [
        {"id": item.task_id, "stage": item.stage, "name": item.name}
        for item in TASKS
    ]
    edges: list[dict[str, str]] = []
    for stage in STAGES:
        task_ids = TASK_IDS_BY_STAGE.get(stage, [])
        for idx in range(len(task_ids) - 1):
            edges.append({"from": task_ids[idx], "to": task_ids[idx + 1], "type": "intra_stage"})
    for idx in range(len(STAGES) - 1):
        from_stage = STAGES[idx]
        to_stage = STAGES[idx + 1]
        from_tasks = TASK_IDS_BY_STAGE.get(from_stage, [])
        to_tasks = TASK_IDS_BY_STAGE.get(to_stage, [])
        if from_tasks and to_tasks:
            edges.append({"from": from_tasks[-1], "to": to_tasks[0], "type": "stage_gate"})
    return {"nodes": nodes, "edges": edges}


def model_versions(settings: Settings) -> dict[str, Any]:
    raw_root = _raw_root(settings)
    model_registry_path = _latest(list(raw_root.glob("p2-04/*/model-registry.json")))
    model_registry = _load_json(model_registry_path) or {}
    canary_path = _latest(list(raw_root.glob("p2-04/*/release-gate-checklist.json")))
    canary = _load_json(canary_path) or {}

    models = model_registry.get("models") or []
    audit = model_registry.get("audit") or []
    model_rows = []
    for item in models:
        metrics = item.get("metrics_snapshot") or {}
        model_rows.append(
            {
                "version": item.get("version"),
                "status": item.get("status"),
                "artifact_dir": item.get("artifact_dir"),
                "release_note": item.get("release_note"),
                "updated_at": item.get("updated_at"),
                "best_valid_loss": metrics.get("best_valid_loss"),
                "threshold": metrics.get("threshold"),
                "feature_count": metrics.get("feature_count"),
            }
        )
    return {
        "model_count": len(model_rows),
        "models": model_rows,
        "audit_count": len(audit),
        "canary_gate": canary.get("canary_gate") or {},
        "prod_after_flow": canary.get("prod_after_flow") or {},
        "sources": {
            "model_registry": _relative_to_repo(settings, model_registry_path),
            "release_gate_checklist": _relative_to_repo(settings, canary_path),
        },
    }


def alerts_trend(settings: Settings) -> dict[str, Any]:
    raw_root = _raw_root(settings)
    scoring_files = sorted(raw_root.glob("p0-04/*/scoring-summary.json"))
    stream_files = sorted(raw_root.glob("p2-02/*/stream-summary.json"))

    scoring_points = []
    for path in scoring_files:
        payload = _load_json(path) or {}
        scoring_points.append(
            {
                "timestamp": payload.get("timestamp"),
                "source": "offline_scoring",
                "event_count": payload.get("event_count"),
                "alert_window_count": payload.get("alert_window_count"),
                "threshold": payload.get("threshold"),
                "path": _relative_to_repo(settings, path),
            }
        )

    stream_points = []
    for path in stream_files:
        payload = _load_json(path) or {}
        stream_points.append(
            {
                "timestamp": payload.get("timestamp"),
                "source": "stream_scoring",
                "event_count": payload.get("event_count"),
                "alert_window_count": payload.get("alert_window_count"),
                "threshold_update_count": payload.get("threshold_update_count"),
                "latency_p95_ms": payload.get("latency_p95_ms"),
                "path": _relative_to_repo(settings, path),
            }
        )

    latest_offline = scoring_points[-1] if scoring_points else None
    latest_stream = stream_points[-1] if stream_points else None
    return {
        "offline_points": scoring_points,
        "stream_points": stream_points,
        "latest": {
            "offline": latest_offline,
            "stream": latest_stream,
        },
    }
