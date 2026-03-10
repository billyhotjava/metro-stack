#!/usr/bin/env python3
"""Run an end-to-end P1 orchestration baseline with observability outputs."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass
class TaskResult:
    name: str
    status: str
    attempts: int
    duration_sec: float
    error_class: str
    log_file: str
    model_version: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run metro P1 orchestration baseline")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--base-model-dir", required=True, help="stable v1 model dir for rollback target")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--train-epochs", type=int, default=1)
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--split", choices=["all", "train", "valid"], default="valid")
    return parser.parse_args()


def classify_error(text: str) -> str:
    lower = text.lower()
    if "not found" in lower or "no such file" in lower:
        return "dependency_or_path_error"
    if "must contain" in lower or "no windows" in lower or "feature" in lower and "missing" in lower:
        return "data_contract_error"
    if "version not found" in lower or "no model in stage" in lower:
        return "registry_error"
    return "runtime_error"


def append_event(path: Path, event: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(event, ensure_ascii=False))
        fp.write("\n")


def run_task(
    *,
    name: str,
    cmd: list[str],
    run_dir: Path,
    events_file: Path,
    request_id: str,
    execution_id: str,
    model_version: str,
    max_retries: int,
) -> TaskResult:
    attempts = 0
    t_start = time.perf_counter()
    last_error = ""
    last_error_class = ""
    log_file = run_dir / f"{name}.log"

    while attempts <= max_retries:
        attempts += 1
        append_event(
            events_file,
            {
                "timestamp": now_utc(),
                "event": "task_start",
                "task": name,
                "attempt": attempts,
                "requestId": request_id,
                "executionId": execution_id,
                "modelVersion": model_version,
                "cmd": cmd,
            },
        )
        proc = subprocess.run(cmd, capture_output=True, text=True)
        with log_file.open("a", encoding="utf-8") as fp:
            fp.write(f"\n=== attempt={attempts} exit={proc.returncode} ===\n")
            if proc.stdout:
                fp.write(proc.stdout)
            if proc.stderr:
                fp.write("\n--- stderr ---\n")
                fp.write(proc.stderr)

        if proc.returncode == 0:
            duration = time.perf_counter() - t_start
            append_event(
                events_file,
                {
                    "timestamp": now_utc(),
                    "event": "task_success",
                    "task": name,
                    "attempt": attempts,
                    "requestId": request_id,
                    "executionId": execution_id,
                    "modelVersion": model_version,
                    "durationSec": duration,
                },
            )
            return TaskResult(name, "success", attempts, duration, "", str(log_file), model_version)

        last_error = (proc.stderr or proc.stdout or "").strip()
        last_error_class = classify_error(last_error)
        append_event(
            events_file,
            {
                "timestamp": now_utc(),
                "event": "task_failure",
                "task": name,
                "attempt": attempts,
                "requestId": request_id,
                "executionId": execution_id,
                "modelVersion": model_version,
                "errorClass": last_error_class,
                "exitCode": proc.returncode,
            },
        )
        if attempts <= max_retries:
            time.sleep(1.0)

    duration = time.perf_counter() - t_start
    raise RuntimeError(
        json.dumps(
            {
                "task": name,
                "attempts": attempts,
                "durationSec": duration,
                "errorClass": last_error_class,
                "error": last_error[-1000:],
            },
            ensure_ascii=False,
        )
    )


def load_registry_prod_version(registry_file: Path) -> tuple[str, str]:
    data = json.loads(registry_file.read_text(encoding="utf-8"))
    for model in data.get("models", []):
        if model.get("status") == "prod":
            return str(model["version"]), str(model["artifact_dir"])
    raise ValueError("no prod model in registry")


def main() -> int:
    args = parse_args()
    dataset_dir = Path(args.dataset_dir)
    base_model_dir = Path(args.base_model_dir)
    run_dir = Path(args.output_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    request_id = f"req-{uuid.uuid4().hex[:10]}"
    execution_id = run_dir.name
    events_file = run_dir / "task-events.jsonl"
    registry_file = run_dir / "registry" / "model-registry.json"
    registry_file.parent.mkdir(parents=True, exist_ok=True)

    py = sys.executable
    base_version = f"metro-lstm-ae-{base_model_dir.name}"
    candidate_version = f"metro-lstm-ae-{execution_id}"

    topology = """graph TD
A[spark_build] --> B[train_candidate]
B --> C[registry_register_v1]
C --> D[registry_promote_v1_prod]
D --> E[registry_register_v2]
E --> F[registry_promote_v2_prod]
F --> G[stream_score_prod]
G --> H[registry_rollback_v1]
H --> I[stream_score_rollback]
"""
    (run_dir / "dag-topology.mmd").write_text(topology, encoding="utf-8")

    task_results: list[TaskResult] = []
    run_start = time.perf_counter()
    status = "success"
    failed_task = ""

    try:
        task_results.append(
            run_task(
                name="spark_build",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.spark.build_training_layers",
                    "--dataset-dir",
                    str(dataset_dir),
                    "--output-dir",
                    str(run_dir / "spark"),
                    "--split",
                    "all",
                    "--master",
                    "local[*]",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="train_candidate",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.training.train_lstm_ae",
                    "--dataset-dir",
                    str(run_dir / "spark" / "dataset-export"),
                    "--output-dir",
                    str(run_dir / "train"),
                    "--epochs",
                    str(args.train_epochs),
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=candidate_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_init",
                cmd=[py, "-m", "metro_mlops.registry.model_registry", "init", "--registry-file", str(registry_file)],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_register_v1",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.registry.model_registry",
                    "register",
                    "--registry-file",
                    str(registry_file),
                    "--version",
                    base_version,
                    "--artifact-dir",
                    str(base_model_dir),
                    "--operator",
                    "codex+billy",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_promote_v1_prod",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.registry.model_registry",
                    "promote",
                    "--registry-file",
                    str(registry_file),
                    "--version",
                    base_version,
                    "--to",
                    "prod",
                    "--operator",
                    "codex+billy",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_register_v2",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.registry.model_registry",
                    "register",
                    "--registry-file",
                    str(registry_file),
                    "--version",
                    candidate_version,
                    "--artifact-dir",
                    str(run_dir / "train"),
                    "--operator",
                    "codex+billy",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=candidate_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_promote_v2_prod",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.registry.model_registry",
                    "promote",
                    "--registry-file",
                    str(registry_file),
                    "--version",
                    candidate_version,
                    "--to",
                    "prod",
                    "--operator",
                    "codex+billy",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=candidate_version,
                max_retries=args.max_retries,
            )
        )

        _, prod_model_dir = load_registry_prod_version(registry_file)
        task_results.append(
            run_task(
                name="stream_score_prod",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.flink.simulate_stream_scoring",
                    "--dataset-dir",
                    str(dataset_dir),
                    "--model-dir",
                    prod_model_dir,
                    "--output-dir",
                    str(run_dir / "stream-prod"),
                    "--split",
                    args.split,
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=candidate_version,
                max_retries=args.max_retries,
            )
        )

        task_results.append(
            run_task(
                name="registry_rollback_v1",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.registry.model_registry",
                    "rollback",
                    "--registry-file",
                    str(registry_file),
                    "--to-version",
                    base_version,
                    "--reason",
                    "p1-04 rollback verification",
                    "--operator",
                    "codex+billy",
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

        _, rollback_model_dir = load_registry_prod_version(registry_file)
        task_results.append(
            run_task(
                name="stream_score_rollback",
                cmd=[
                    py,
                    "-m",
                    "metro_mlops.flink.simulate_stream_scoring",
                    "--dataset-dir",
                    str(dataset_dir),
                    "--model-dir",
                    rollback_model_dir,
                    "--output-dir",
                    str(run_dir / "stream-rollback"),
                    "--split",
                    args.split,
                ],
                run_dir=run_dir,
                events_file=events_file,
                request_id=request_id,
                execution_id=execution_id,
                model_version=base_version,
                max_retries=args.max_retries,
            )
        )

    except Exception as exc:  # noqa: BLE001
        status = "failed"
        failed_task = str(exc)

    duration_total = time.perf_counter() - run_start
    retries_total = sum(max(0, t.attempts - 1) for t in task_results)

    metrics_csv = run_dir / "task-metrics.csv"
    with metrics_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "task",
                "status",
                "attempts",
                "duration_sec",
                "error_class",
                "log_file",
                "requestId",
                "executionId",
                "modelVersion",
            ]
        )
        for t in task_results:
            writer.writerow(
                [
                    t.name,
                    t.status,
                    t.attempts,
                    f"{t.duration_sec:.6f}",
                    t.error_class,
                    t.log_file,
                    request_id,
                    execution_id,
                    t.model_version,
                ]
            )

    summary = {
        "timestamp": now_utc(),
        "requestId": request_id,
        "executionId": execution_id,
        "status": status,
        "failedTask": failed_task,
        "durationSec": duration_total,
        "taskCount": len(task_results),
        "successCount": sum(1 for t in task_results if t.status == "success"),
        "retryCount": retries_total,
        "datasetDir": str(dataset_dir),
        "baseModelDir": str(base_model_dir),
        "registryFile": str(registry_file),
        "taskMetricsCsv": str(metrics_csv),
        "eventLog": str(events_file),
        "dagTopology": str(run_dir / "dag-topology.mmd"),
    }
    with (run_dir / "dag-run-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if status == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())

