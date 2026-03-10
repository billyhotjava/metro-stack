from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status

from .config import Settings, load_settings
from .insights import alerts_trend, benchmark_snapshot, dependency_graph, model_versions, stage_overview, task_evidence
from .models import (
    RunLogResponse,
    RunSummary,
    SkillExecutionRequest,
    SkillExecutionResponse,
    TaskRunRequest,
    TaskSummary,
)
from .security import (
    UserContext,
    require_cancel_access,
    require_execute_access,
    require_read_access,
    require_user,
)
from .skill_catalog import SKILLS, SKILL_BY_ID
from .task_runner import TaskRunner

settings: Settings = load_settings()
runner = TaskRunner(settings)

app = FastAPI(title=settings.app_name, version=settings.app_version)


def _health_payload() -> dict[str, object]:
    return {
        "service": settings.app_name,
        "pack_id": settings.pack_id,
        "version": settings.app_version,
        "status": "UP",
        "repo_root": str(settings.repo_root),
        "backend_root": str(settings.backend_root),
        "runtime_dir": str(settings.runtime_dir),
        "artifact_root": str(settings.artifact_root),
    }


@app.get("/health")
def health_root() -> dict[str, object]:
    return _health_payload()


@app.get("/api/health")
def health() -> dict[str, object]:
    return _health_payload()


def _viewer_dep(request: Request) -> UserContext:
    return require_read_access(require_user(request, settings), settings)


def _executor_dep(request: Request) -> UserContext:
    return require_execute_access(require_user(request, settings), settings)


def _canceller_dep(request: Request) -> UserContext:
    return require_cancel_access(require_user(request, settings), settings)


@app.get("/api/skills")
def list_skills() -> dict[str, object]:
    return {
        "packId": settings.pack_id,
        "skills": [
            {
                "skillId": item.skill_id,
                "displayName": item.display_name,
                "description": item.description,
                "executionMode": item.execution_mode,
                "target": item.target,
            }
            for item in SKILLS
        ],
    }


@app.post("/api/skill/execute", response_model=SkillExecutionResponse)
def execute_skill(body: SkillExecutionRequest) -> SkillExecutionResponse:
    if body.packId and body.packId != settings.pack_id:
        raise HTTPException(status_code=400, detail=f"pack mismatch: expected {settings.pack_id}")

    skill = SKILL_BY_ID.get(body.skillId)
    if not skill:
        raise HTTPException(status_code=404, detail=f"unknown skillId: {body.skillId}")

    params = body.params or {}
    args = [str(item) for item in params.get("args", [])]
    env_overrides = {str(k): str(v) for k, v in (params.get("env") or {}).items()}
    dry_run = bool(params.get("dryRun", False))
    requested_by = str((body.context or {}).get("userId") or (body.context or {}).get("username") or "pack-rpc")

    try:
        if skill.execution_mode == "stage":
            run = runner.start_stage_run(
                stage=skill.target,
                args=args,
                env_overrides=env_overrides,
                requested_by=requested_by,
                dry_run=dry_run,
            )
        else:
            run = runner.start_run(
                task_id=skill.target,
                args=args,
                env_overrides=env_overrides,
                requested_by=requested_by,
                dry_run=dry_run,
            )
    except ValueError as ex:
        raise HTTPException(status_code=404, detail=str(ex)) from ex
    except FileNotFoundError as ex:
        raise HTTPException(status_code=500, detail=str(ex)) from ex
    except PermissionError as ex:
        raise HTTPException(status_code=403, detail=str(ex)) from ex

    summary = f"{skill.display_name} queued as run {run['run_id']}"
    if dry_run:
        summary = f"{skill.display_name} validated in dry-run mode"
    return SkillExecutionResponse(
        summary=summary,
        data={
            "packId": settings.pack_id,
            "skillId": skill.skill_id,
            "run": run,
        },
    )


@app.get("/api/tasks", response_model=list[TaskSummary])
def list_tasks(_: UserContext = Depends(_viewer_dep)) -> list[TaskSummary]:
    return [TaskSummary.model_validate(item) for item in runner.list_tasks()]


@app.get("/api/tasks/{task_id}/evidence")
def get_task_evidence(task_id: str, _: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    try:
        return task_evidence(settings, task_id)
    except ValueError as ex:
        raise HTTPException(status_code=404, detail=str(ex)) from ex


@app.post("/api/tasks/{task_id}/runs", response_model=RunSummary, status_code=status.HTTP_201_CREATED)
def run_task(task_id: str, body: TaskRunRequest, user: UserContext = Depends(_executor_dep)) -> RunSummary:
    try:
        run = runner.start_run(
            task_id=task_id,
            args=body.args,
            env_overrides=body.env,
            requested_by=user.username,
            dry_run=body.dry_run,
        )
    except ValueError as ex:
        raise HTTPException(status_code=404, detail=str(ex)) from ex
    except FileNotFoundError as ex:
        raise HTTPException(status_code=500, detail=str(ex)) from ex
    except PermissionError as ex:
        raise HTTPException(status_code=403, detail=str(ex)) from ex

    return RunSummary.model_validate(run)


@app.get("/api/stages")
def list_stages(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    task_rows = runner.list_tasks()
    stage_summary = runner.latest_stage_summary()
    return stage_overview(settings, task_rows, stage_summary)


@app.post("/api/stages/{stage}/runs", response_model=RunSummary, status_code=status.HTTP_201_CREATED)
def run_stage_pipeline(stage: str, body: TaskRunRequest, user: UserContext = Depends(_executor_dep)) -> RunSummary:
    try:
        run = runner.start_stage_run(
            stage=stage,
            args=body.args,
            env_overrides=body.env,
            requested_by=user.username,
            dry_run=body.dry_run,
        )
    except ValueError as ex:
        raise HTTPException(status_code=404, detail=str(ex)) from ex
    except PermissionError as ex:
        raise HTTPException(status_code=403, detail=str(ex)) from ex
    return RunSummary.model_validate(run)


@app.get("/api/runs", response_model=list[RunSummary])
def list_runs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    _: UserContext = Depends(_viewer_dep),
) -> list[RunSummary]:
    return [RunSummary.model_validate(item) for item in runner.list_runs(status=status_filter, limit=limit)]


@app.get("/api/runs/{run_id}", response_model=RunSummary)
def get_run(run_id: str, _: UserContext = Depends(_viewer_dep)) -> RunSummary:
    run = runner.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"run not found: {run_id}")
    return RunSummary.model_validate(run)


@app.get("/api/runs/{run_id}/log", response_model=RunLogResponse)
def tail_log(
    run_id: str,
    lines: int = Query(default=200, ge=1, le=2000),
    _: UserContext = Depends(_viewer_dep),
) -> RunLogResponse:
    try:
        content = runner.read_log_tail(run_id, lines=lines)
    except KeyError as ex:
        raise HTTPException(status_code=404, detail=f"run not found: {run_id}") from ex
    return RunLogResponse(run_id=run_id, lines=content)


@app.get("/api/runs/{run_id}/artifacts")
def run_artifacts(run_id: str, limit: int = Query(default=200, ge=1, le=1000), _: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    try:
        return runner.list_run_artifacts(run_id, limit=limit)
    except KeyError as ex:
        raise HTTPException(status_code=404, detail=f"run not found: {run_id}") from ex


@app.post("/api/runs/{run_id}/cancel", response_model=RunSummary)
def cancel_run(run_id: str, user: UserContext = Depends(_canceller_dep)) -> RunSummary:
    try:
        run = runner.cancel_run(run_id, requested_by=user.username)
    except KeyError as ex:
        raise HTTPException(status_code=404, detail=f"run not found: {run_id}") from ex
    return RunSummary.model_validate(run)


@app.get("/api/summary/stages")
def stage_summary(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return {
        "stages": runner.latest_stage_summary(),
        "runtime_dir": str(settings.runtime_dir),
        "metro_scripts_dir": str(settings.metro_scripts_dir),
        "artifact_root": str(settings.artifact_root),
    }


@app.get("/api/benchmark")
def benchmark(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return benchmark_snapshot(settings)


@app.get("/api/pipeline/dependencies")
def pipeline_dependencies(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return dependency_graph()


@app.get("/api/models/versions")
def models_versions(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return model_versions(settings)


@app.get("/api/alerts/trend")
def alerts_trend_view(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return alerts_trend(settings)


@app.get("/api/metro/assets")
def metro_assets(_: UserContext = Depends(_viewer_dep)) -> dict[str, object]:
    return {
        "pack_id": settings.pack_id,
        "metro_source_dir": str(settings.metro_source_dir),
        "third_party_dir": str(settings.third_party_dir),
        "scripts": sorted([path.name for path in settings.metro_scripts_dir.glob("run-*.sh")]),
        "third_party_exists": settings.third_party_dir.exists(),
        "artifact_root": str(settings.artifact_root),
    }


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "message": "use /health, /api/skill/execute, /api/tasks",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.api_port)
