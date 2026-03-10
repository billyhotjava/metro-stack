from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _as_csv(value: str | None, default: list[str]) -> list[str]:
    if value is None:
        return list(default)
    out = [item.strip() for item in value.split(",") if item and item.strip()]
    return out if out else list(default)


def _default_repo_root() -> Path:
    # source/dts-mlops/app/config.py -> repo root
    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_version: str
    api_port: int
    repo_root: Path
    metro_source_dir: Path
    metro_scripts_dir: Path
    runtime_dir: Path
    allow_task_execution: bool
    require_trusted_headers: bool
    max_runs: int
    read_permissions: list[str]
    execute_permissions: list[str]
    cancel_permissions: list[str]



def load_settings() -> Settings:
    repo_root = Path(os.getenv("DTS_MLOPS_REPO_ROOT", str(_default_repo_root()))).resolve()
    metro_source_dir = Path(os.getenv("DTS_MLOPS_METRO_SOURCE_DIR", str(repo_root / "source/dts-mlops/metro"))).resolve()
    runtime_dir = Path(os.getenv("DTS_MLOPS_RUNTIME_DIR", str(repo_root / "services/dts-mlops/runtime"))).resolve()

    return Settings(
        app_name="dts-mlops",
        app_version=os.getenv("DTS_MLOPS_VERSION", "3.0.1"),
        api_port=int(os.getenv("DTS_MLOPS_API_PORT", "8080")),
        repo_root=repo_root,
        metro_source_dir=metro_source_dir,
        metro_scripts_dir=metro_source_dir / "scripts",
        runtime_dir=runtime_dir,
        allow_task_execution=_as_bool(os.getenv("DTS_MLOPS_ALLOW_TASK_EXECUTION"), True),
        require_trusted_headers=_as_bool(os.getenv("DTS_MLOPS_REQUIRE_TRUSTED_HEADERS"), True),
        max_runs=int(os.getenv("DTS_MLOPS_MAX_RUNS", "500")),
        read_permissions=_as_csv(
            os.getenv("DTS_MLOPS_READ_PERMISSIONS"),
            ["mlops.metro.view", "mlops.metro.ops", "mlops.metro.admin"],
        ),
        execute_permissions=_as_csv(
            os.getenv("DTS_MLOPS_EXECUTE_PERMISSIONS"),
            ["mlops.metro.ops", "mlops.metro.admin"],
        ),
        cancel_permissions=_as_csv(
            os.getenv("DTS_MLOPS_CANCEL_PERMISSIONS"),
            ["mlops.metro.admin", "mlops.metro.ops"],
        ),
    )
