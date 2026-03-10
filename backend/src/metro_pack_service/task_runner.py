from __future__ import annotations

import json
import os
import subprocess
import threading
import uuid
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import Settings
from .task_catalog import STAGES, TASKS, TASK_BY_ID, TASK_IDS_BY_STAGE, resolve_script_path


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _to_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


class TaskRunner:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.RLock()
        self._runs: dict[str, dict[str, Any]] = {}
        self._run_order: deque[str] = deque()
        self._threads: dict[str, threading.Thread] = {}
        self._processes: dict[str, subprocess.Popen[str]] = {}

        self.runs_dir = self.settings.runtime_dir / "runs"
        self.logs_dir = self.settings.runtime_dir / "logs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self._load_runs_from_disk()

    def _load_runs_from_disk(self) -> None:
        for file in sorted(self.runs_dir.glob("*.json")):
            try:
                run = json.loads(file.read_text(encoding="utf-8"))
                run_id = str(run.get("run_id", "")).strip()
                if not run_id:
                    continue
                self._runs[run_id] = run
                self._run_order.append(run_id)
            except Exception:
                continue
        self._trim_history_if_needed()

    def _trim_history_if_needed(self) -> None:
        while len(self._run_order) > self.settings.max_runs:
            run_id = self._run_order.popleft()
            run = self._runs.pop(run_id, None)
            if not run:
                continue
            run_path = self.runs_dir / f"{run_id}.json"
            if run_path.exists():
                run_path.unlink(missing_ok=True)

    def _save_run(self, run: dict[str, Any]) -> None:
        run_id = run["run_id"]
        with (self.runs_dir / f"{run_id}.json").open("w", encoding="utf-8") as fp:
            json.dump(run, fp, ensure_ascii=False, indent=2)
            fp.write("\n")

    def list_tasks(self) -> list[dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        with self._lock:
            for run_id in reversed(self._run_order):
                run = self._runs.get(run_id)
                if not run:
                    continue
                task_id = run.get("task_id")
                if task_id and task_id not in latest:
                    latest[task_id] = run

        out: list[dict[str, Any]] = []
        for task in TASKS:
            item = {
                "task_id": task.task_id,
                "stage": task.stage,
                "name": task.name,
                "script": task.script,
                "description": task.description,
                "latest_status": None,
                "latest_run_id": None,
                "latest_finished_at": None,
            }
            if task.task_id in latest:
                run = latest[task.task_id]
                item["latest_status"] = run.get("status")
                item["latest_run_id"] = run.get("run_id")
                item["latest_finished_at"] = run.get("finished_at")
            out.append(item)
        return out

    def list_runs(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            run_ids = list(self._run_order)
            out: list[dict[str, Any]] = []
            for run_id in reversed(run_ids):
                run = self._runs.get(run_id)
                if not run:
                    continue
                if status and run.get("status") != status:
                    continue
                out.append(run)
                if len(out) >= limit:
                    break
            return out

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._runs.get(run_id)

    def start_run(
        self,
        task_id: str,
        args: list[str],
        env_overrides: dict[str, str],
        requested_by: str,
        dry_run: bool,
    ) -> dict[str, Any]:
        if task_id not in TASK_BY_ID:
            raise ValueError(f"unknown task_id: {task_id}")
        if not self.settings.allow_task_execution and not dry_run:
            raise PermissionError("task execution is disabled by DTS_MLOPS_ALLOW_TASK_EXECUTION")

        script_path = resolve_script_path(self.settings.metro_scripts_dir, task_id)
        if not script_path.exists():
            raise FileNotFoundError(f"script not found: {script_path}")

        run_id = uuid.uuid4().hex[:12]
        log_file = self.logs_dir / f"{run_id}.log"

        command = ["bash", str(script_path)]
        if args:
            command.extend(args)

        run = {
            "run_id": run_id,
            "task_id": task_id,
            "stage": TASK_BY_ID[task_id].stage,
            "status": "queued" if not dry_run else "succeeded",
            "requested_by": requested_by,
            "created_at": _to_iso(_utc_now()),
            "started_at": _to_iso(_utc_now()) if dry_run else None,
            "finished_at": _to_iso(_utc_now()) if dry_run else None,
            "exit_code": 0 if dry_run else None,
            "log_file": str(log_file),
            "output_dir": None,
            "command": command,
            "error_message": None,
            "args": list(args),
            "env_overrides": env_overrides,
            "dry_run": dry_run,
        }

        if dry_run:
            with log_file.open("w", encoding="utf-8") as fp:
                fp.write("[dry-run] command: " + " ".join(command) + "\n")

        with self._lock:
            self._runs[run_id] = run
            self._run_order.append(run_id)
            self._trim_history_if_needed()
            self._save_run(run)

        if not dry_run:
            thread = threading.Thread(
                target=self._execute_run,
                args=(run_id, command, requested_by, env_overrides),
                name=f"mlops-task-{run_id}",
                daemon=True,
            )
            with self._lock:
                self._threads[run_id] = thread
            thread.start()

        return run

    def start_stage_run(
        self,
        stage: str,
        args: list[str],
        env_overrides: dict[str, str],
        requested_by: str,
        dry_run: bool,
    ) -> dict[str, Any]:
        normalized_stage = stage.upper().strip()
        if normalized_stage not in STAGES:
            raise ValueError(f"unknown stage: {stage}")
        if not self.settings.allow_task_execution and not dry_run:
            raise PermissionError("task execution is disabled by DTS_MLOPS_ALLOW_TASK_EXECUTION")

        task_ids = TASK_IDS_BY_STAGE.get(normalized_stage, [])
        if not task_ids:
            raise ValueError(f"no tasks found for stage: {normalized_stage}")

        run_id = uuid.uuid4().hex[:12]
        log_file = self.logs_dir / f"{run_id}.log"
        command = ["stage-pipeline", normalized_stage]
        run = {
            "run_id": run_id,
            "task_id": f"{normalized_stage}-PIPELINE",
            "stage": normalized_stage,
            "status": "queued" if not dry_run else "succeeded",
            "requested_by": requested_by,
            "created_at": _to_iso(_utc_now()),
            "started_at": _to_iso(_utc_now()) if dry_run else None,
            "finished_at": _to_iso(_utc_now()) if dry_run else None,
            "exit_code": 0 if dry_run else None,
            "log_file": str(log_file),
            "output_dir": None,
            "command": command,
            "error_message": None,
            "args": list(args),
            "env_overrides": env_overrides,
            "dry_run": dry_run,
            "run_type": "stage_pipeline",
            "task_sequence": task_ids,
        }
        if dry_run:
            with log_file.open("w", encoding="utf-8") as fp:
                fp.write("[dry-run] stage pipeline: " + normalized_stage + "\n")
                for task_id in task_ids:
                    fp.write(f"[dry-run] task: {task_id}\n")

        with self._lock:
            self._runs[run_id] = run
            self._run_order.append(run_id)
            self._trim_history_if_needed()
            self._save_run(run)

        if not dry_run:
            thread = threading.Thread(
                target=self._execute_stage_run,
                args=(run_id, normalized_stage, task_ids, args, requested_by, env_overrides),
                name=f"mlops-stage-{run_id}",
                daemon=True,
            )
            with self._lock:
                self._threads[run_id] = thread
            thread.start()
        return run

    def cancel_run(self, run_id: str, requested_by: str) -> dict[str, Any]:
        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                raise KeyError(run_id)
            process = self._processes.get(run_id)
            if process is None:
                return run
            process.terminate()
            run["status"] = "cancelled"
            run["finished_at"] = _to_iso(_utc_now())
            run["error_message"] = f"cancelled by {requested_by}"
            self._save_run(run)
            return run

    def read_log_tail(self, run_id: str, lines: int = 200) -> list[str]:
        run = self.get_run(run_id)
        if not run:
            raise KeyError(run_id)
        log_path = Path(run["log_file"])
        if not log_path.exists():
            return []
        data = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        return data[-max(1, min(lines, 2000)) :]

    def _build_runtime_env(self, env_overrides: dict[str, str]) -> dict[str, str]:
        env = os.environ.copy()
        env.setdefault("METRO_PACK_ROOT", str(self.settings.repo_root))
        env.setdefault("METRO_BACKEND_ROOT", str(self.settings.backend_root))
        env.setdefault("METRO_SOURCE_ROOT", str(self.settings.metro_source_dir))
        env.setdefault("METRO_SCRIPTS_DIR", str(self.settings.metro_scripts_dir))
        env.setdefault("METRO_RUNTIME_DIR", str(self.settings.runtime_dir))
        env.setdefault("METRO_ARTIFACT_ROOT", str(self.settings.artifact_root))
        env.setdefault("METRO_THIRD_PARTY_DIR", str(self.settings.third_party_dir))
        env.update({k: str(v) for k, v in (env_overrides or {}).items()})
        return env

    def _execute_run(self, run_id: str, command: list[str], requested_by: str, env_overrides: dict[str, str]) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                return
            run["status"] = "running"
            run["started_at"] = _to_iso(_utc_now())
            self._save_run(run)

        env = self._build_runtime_env(env_overrides)

        log_path = Path(self._runs[run_id]["log_file"])
        log_path.parent.mkdir(parents=True, exist_ok=True)

        detected_output_dir: str | None = None
        exit_code = 1
        error_message: str | None = None

        with log_path.open("a", encoding="utf-8") as log_fp:
            log_fp.write(f"[run] started_at={_to_iso(_utc_now())} requested_by={requested_by}\n")
            log_fp.write(f"[run] cwd={self.settings.repo_root}\n")
            log_fp.write(f"[run] command={' '.join(command)}\n")
            log_fp.flush()

            try:
                process = subprocess.Popen(
                    command,
                    cwd=str(self.settings.repo_root),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                with self._lock:
                    self._processes[run_id] = process

                if process.stdout is not None:
                    for line in process.stdout:
                        log_fp.write(line)
                        if "Saved" in line and " in:" in line:
                            marker = line.split(" in:", 1)[1].strip()
                            if marker:
                                detected_output_dir = marker
                        log_fp.flush()
                exit_code = process.wait()
            except Exception as ex:  # noqa: BLE001
                error_message = str(ex)
                log_fp.write(f"[run] ERROR: {error_message}\n")
            finally:
                with self._lock:
                    self._processes.pop(run_id, None)

        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                return
            if run.get("status") != "cancelled":
                run["status"] = "succeeded" if exit_code == 0 and not error_message else "failed"
            run["finished_at"] = _to_iso(_utc_now())
            run["exit_code"] = exit_code
            run["error_message"] = error_message
            if detected_output_dir:
                run["output_dir"] = detected_output_dir
            self._save_run(run)
            self._threads.pop(run_id, None)

    def _execute_stage_run(
        self,
        run_id: str,
        stage: str,
        task_ids: list[str],
        args: list[str],
        requested_by: str,
        env_overrides: dict[str, str],
    ) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                return
            run["status"] = "running"
            run["started_at"] = _to_iso(_utc_now())
            self._save_run(run)

        env = self._build_runtime_env(env_overrides)

        log_path = Path(self._runs[run_id]["log_file"])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stage_outputs: list[str] = []
        last_exit_code = 0
        error_message: str | None = None

        with log_path.open("a", encoding="utf-8") as log_fp:
            log_fp.write(f"[stage] started_at={_to_iso(_utc_now())} stage={stage} requested_by={requested_by}\n")
            log_fp.write(f"[stage] cwd={self.settings.repo_root}\n")
            log_fp.flush()
            for task_id in task_ids:
                script_path = resolve_script_path(self.settings.metro_scripts_dir, task_id)
                if not script_path.exists():
                    error_message = f"script not found: {script_path}"
                    last_exit_code = 127
                    log_fp.write(f"[stage] ERROR: {error_message}\n")
                    log_fp.flush()
                    break
                task_cmd = ["bash", str(script_path)]
                if args:
                    task_cmd.extend(args)
                log_fp.write(f"[stage] task={task_id} command={' '.join(task_cmd)}\n")
                log_fp.flush()
                try:
                    process = subprocess.Popen(
                        task_cmd,
                        cwd=str(self.settings.repo_root),
                        env=env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        bufsize=1,
                    )
                    with self._lock:
                        self._processes[run_id] = process
                    detected_output_dir: str | None = None
                    if process.stdout is not None:
                        for line in process.stdout:
                            log_fp.write(line)
                            if "Saved" in line and " in:" in line:
                                marker = line.split(" in:", 1)[1].strip()
                                if marker:
                                    detected_output_dir = marker
                            log_fp.flush()
                    last_exit_code = process.wait()
                    if detected_output_dir:
                        stage_outputs.append(detected_output_dir)
                    if last_exit_code != 0:
                        error_message = f"task {task_id} failed with exit code {last_exit_code}"
                        log_fp.write(f"[stage] ERROR: {error_message}\n")
                        log_fp.flush()
                        break
                except Exception as ex:  # noqa: BLE001
                    error_message = f"task {task_id} failed: {ex}"
                    last_exit_code = 1
                    log_fp.write(f"[stage] ERROR: {error_message}\n")
                    log_fp.flush()
                    break
                finally:
                    with self._lock:
                        self._processes.pop(run_id, None)

        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                return
            if run.get("status") != "cancelled":
                run["status"] = "succeeded" if last_exit_code == 0 and not error_message else "failed"
            run["finished_at"] = _to_iso(_utc_now())
            run["exit_code"] = last_exit_code
            run["error_message"] = error_message
            if stage_outputs:
                run["stage_outputs"] = stage_outputs
                run["output_dir"] = stage_outputs[-1]
            self._save_run(run)
            self._threads.pop(run_id, None)

    def latest_stage_summary(self) -> dict[str, dict[str, Any]]:
        summary: dict[str, dict[str, Any]] = {
            stage: {"total": 0, "succeeded": 0, "failed": 0, "running": 0, "queued": 0} for stage in STAGES
        }

        with self._lock:
            for run_id in reversed(self._run_order):
                run = self._runs.get(run_id)
                if not run:
                    continue
                stage = str(run.get("stage", ""))
                status = str(run.get("status", ""))
                if stage not in summary:
                    continue
                summary[stage]["total"] += 1
                if status in summary[stage]:
                    summary[stage][status] += 1
        return summary

    def list_run_artifacts(self, run_id: str, limit: int = 200) -> dict[str, Any]:
        run = self.get_run(run_id)
        if not run:
            raise KeyError(run_id)

        output_paths: list[Path] = []
        output_dir = run.get("output_dir")
        if isinstance(output_dir, str) and output_dir.strip():
            output_paths.append(self._normalize_output_path(output_dir.strip()))

        for item in run.get("stage_outputs", []) or []:
            if isinstance(item, str) and item.strip():
                output_paths.append(self._normalize_output_path(item.strip()))

        unique_roots: list[Path] = []
        seen = set()
        for path in output_paths:
            key = str(path.resolve()) if path.exists() else str(path)
            if key in seen:
                continue
            seen.add(key)
            unique_roots.append(path)

        files: list[dict[str, Any]] = []
        for root in unique_roots:
            if not root.exists() or not root.is_dir():
                continue
            for file in root.rglob("*"):
                if not file.is_file():
                    continue
                files.append(
                    {
                        "path": self._relative_to_repo(file),
                        "size_bytes": file.stat().st_size,
                        "updated_at": _to_iso(datetime.fromtimestamp(file.stat().st_mtime, tz=UTC)),
                    }
                )

        files.sort(key=lambda item: str(item.get("updated_at", "")), reverse=True)
        return {
            "run_id": run_id,
            "output_dirs": [self._relative_to_repo(path) for path in unique_roots],
            "file_count": len(files),
            "files": files[: max(1, min(limit, 1000))],
        }

    def _normalize_output_path(self, value: str) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return (self.settings.repo_root / path).resolve()

    def _relative_to_repo(self, path: Path) -> str:
        try:
            return str(path.resolve().relative_to(self.settings.repo_root.resolve()))
        except Exception:
            return str(path)
