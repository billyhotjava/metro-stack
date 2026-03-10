from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TaskRunRequest(BaseModel):
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    dry_run: bool = False


class TaskSummary(BaseModel):
    task_id: str
    stage: str
    name: str
    script: str
    description: str
    latest_status: str | None = None
    latest_run_id: str | None = None
    latest_finished_at: datetime | None = None


class RunSummary(BaseModel):
    run_id: str
    task_id: str
    stage: str
    status: str
    requested_by: str
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    exit_code: int | None = None
    log_file: str
    output_dir: str | None = None
    command: list[str]
    error_message: str | None = None
    args: list[str] = Field(default_factory=list)
    env_overrides: dict[str, str] = Field(default_factory=dict)
    dry_run: bool = False
    run_type: str | None = None
    task_sequence: list[str] | None = None
    stage_outputs: list[str] | None = None


class RunLogResponse(BaseModel):
    run_id: str
    lines: list[str]


class SkillExecutionRequest(BaseModel):
    packId: str
    skillId: str
    params: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class SkillExecutionResponse(BaseModel):
    data: dict[str, Any]
    summary: str
