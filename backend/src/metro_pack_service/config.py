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


def _default_pack_root() -> Path:
    # backend/src/metro_pack_service/config.py -> metro-stack root
    return Path(__file__).resolve().parents[3]


def _first_env(*names: str, default: str) -> str:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value
    return default


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_version: str
    pack_id: str
    api_port: int
    repo_root: Path
    backend_root: Path
    metro_source_dir: Path
    metro_scripts_dir: Path
    runtime_dir: Path
    artifact_root: Path
    third_party_dir: Path
    allow_task_execution: bool
    require_trusted_headers: bool
    max_runs: int
    read_permissions: list[str]
    execute_permissions: list[str]
    cancel_permissions: list[str]


def load_settings() -> Settings:
    repo_root = Path(
        _first_env(
            "METRO_PACK_ROOT",
            "DTS_MLOPS_REPO_ROOT",
            default=str(_default_pack_root()),
        )
    ).resolve()
    backend_root = Path(
        _first_env(
            "METRO_BACKEND_ROOT",
            default=str(repo_root / "backend"),
        )
    ).resolve()
    runtime_dir = Path(
        _first_env(
            "METRO_RUNTIME_DIR",
            "DTS_MLOPS_RUNTIME_DIR",
            default=str(repo_root / "runtime"),
        )
    ).resolve()
    artifact_root = Path(
        _first_env(
            "METRO_ARTIFACT_ROOT",
            default=str(runtime_dir / "artifacts"),
        )
    ).resolve()
    metro_source_dir = Path(
        _first_env(
            "METRO_SOURCE_DIR",
            "DTS_MLOPS_METRO_SOURCE_DIR",
            default=str(backend_root / "src"),
        )
    ).resolve()
    metro_scripts_dir = Path(
        _first_env(
            "METRO_SCRIPTS_DIR",
            default=str(backend_root / "scripts"),
        )
    ).resolve()
    third_party_dir = Path(
        _first_env(
            "METRO_THIRD_PARTY_DIR",
            default=str(runtime_dir / "metro"),
        )
    ).resolve()

    return Settings(
        app_name="metro-pack-service",
        app_version=_first_env("METRO_PACK_VERSION", "DTS_MLOPS_VERSION", default="3.0.1"),
        pack_id=_first_env("METRO_PACK_ID", default="metro-pack"),
        api_port=int(_first_env("METRO_PACK_API_PORT", "DTS_MLOPS_API_PORT", default="8080")),
        repo_root=repo_root,
        backend_root=backend_root,
        metro_source_dir=metro_source_dir,
        metro_scripts_dir=metro_scripts_dir,
        runtime_dir=runtime_dir,
        artifact_root=artifact_root,
        third_party_dir=third_party_dir,
        allow_task_execution=_as_bool(
            os.getenv("METRO_PACK_ALLOW_TASK_EXECUTION") or os.getenv("DTS_MLOPS_ALLOW_TASK_EXECUTION"),
            True,
        ),
        require_trusted_headers=_as_bool(
            os.getenv("METRO_PACK_REQUIRE_TRUSTED_HEADERS") or os.getenv("DTS_MLOPS_REQUIRE_TRUSTED_HEADERS"),
            True,
        ),
        max_runs=int(_first_env("METRO_PACK_MAX_RUNS", "DTS_MLOPS_MAX_RUNS", default="500")),
        read_permissions=_as_csv(
            os.getenv("METRO_PACK_READ_PERMISSIONS") or os.getenv("DTS_MLOPS_READ_PERMISSIONS"),
            ["pack.metro.view", "pack.metro.operate", "pack.metro.admin"],
        ),
        execute_permissions=_as_csv(
            os.getenv("METRO_PACK_EXECUTE_PERMISSIONS") or os.getenv("DTS_MLOPS_EXECUTE_PERMISSIONS"),
            ["pack.metro.operate", "pack.metro.admin"],
        ),
        cancel_permissions=_as_csv(
            os.getenv("METRO_PACK_CANCEL_PERMISSIONS") or os.getenv("DTS_MLOPS_CANCEL_PERMISSIONS"),
            ["pack.metro.admin", "pack.metro.operate"],
        ),
    )
