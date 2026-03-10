#!/usr/bin/env python3
"""Generate rollout templates and capacity/cost plans for multi-line deployment."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-line rollout and capacity planner")
    parser.add_argument("--dataset-summary", required=True)
    parser.add_argument("--stream-summary", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--traffic-profile", default="")
    parser.add_argument("--line-ids", default="shl9,shl10")
    parser.add_argument("--peak-multipliers", default="1,3,5")
    parser.add_argument("--utilization-target", type=float, default=0.7)
    parser.add_argument("--instance-cpu-cores", type=int, default=2)
    parser.add_argument("--instance-memory-gb", type=int, default=4)
    parser.add_argument("--price-per-core-month", type=float, default=15.0)
    parser.add_argument("--price-per-gb-month", type=float, default=3.0)
    parser.add_argument("--platform-overhead-month", type=float, default=500.0)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def parse_float_csv(value: str) -> list[float]:
    return [float(x.strip()) for x in value.split(",") if x.strip()]


def normalize_line_profiles(
    dataset: dict[str, Any],
    line_ids: list[str],
    multipliers: list[float],
    traffic_profile: dict[str, Any] | None,
    default_base_wps: float,
) -> list[dict[str, Any]]:
    if traffic_profile:
        rows = traffic_profile.get("lines", [])
        if not isinstance(rows, list) or not rows:
            raise ValueError("traffic profile lines must be a non-empty list")

        normalized: list[dict[str, Any]] = []
        for idx, row in enumerate(rows):
            line_id = str(row.get("line_id", "")).strip()
            if not line_id:
                raise ValueError(f"traffic profile lines[{idx}] missing line_id")

            normalized.append(
                {
                    "line_id": line_id,
                    "line_name": str(row.get("line_name") or f"metro-{line_id}"),
                    "base_wps": float(row.get("base_wps", default_base_wps)),
                    "peak_multiplier": float(row.get("peak_multiplier", max(multipliers))),
                    "resource_tier": str(row.get("resource_tier", "standard")),
                    "dataset_dir": str(row.get("dataset_dir") or dataset["data_dir"]),
                }
            )
        return normalized

    normalized = []
    for idx, line_id in enumerate(line_ids):
        normalized.append(
            {
                "line_id": line_id,
                "line_name": f"metro-{line_id}",
                "base_wps": default_base_wps,
                "peak_multiplier": max(multipliers),
                "resource_tier": "standard" if idx == 0 else "standard-plus",
                "dataset_dir": dataset["data_dir"],
            }
        )
    return normalized


def write_json(path: Path, obj: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fp:
        json.dump(obj, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def write_yaml(path: Path, obj: dict[str, Any], indent: int = 0) -> None:
    lines: list[str] = []

    def emit(key: str, value: Any, level: int) -> None:
        prefix = "  " * level
        if isinstance(value, dict):
            lines.append(f"{prefix}{key}:")
            for k, v in value.items():
                emit(k, v, level + 1)
        elif isinstance(value, list):
            lines.append(f"{prefix}{key}:")
            for item in value:
                if isinstance(item, dict):
                    lines.append(f"{prefix}  -")
                    for k, v in item.items():
                        emit(k, v, level + 2)
                else:
                    lines.append(f"{prefix}  - {item}")
        else:
            lines.append(f"{prefix}{key}: {value}")

    for k, v in obj.items():
        emit(k, v, indent)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset = load_json(Path(args.dataset_summary))
    stream = load_json(Path(args.stream_summary))

    line_ids = [x.strip() for x in args.line_ids.split(",") if x.strip()]
    multipliers = parse_float_csv(args.peak_multipliers)

    t_min = parse_time(dataset["time_min"])
    t_max = parse_time(dataset["time_max"])
    duration_seconds = max((t_max - t_min).total_seconds(), 1.0)
    default_base_wps = float(dataset["window_count"]) / duration_seconds

    latency_p95_ms = float(stream.get("latency_p95_ms", 1.0))
    latency_p95_s = max(latency_p95_ms / 1000.0, 1e-6)
    throughput_per_instance = (1.0 / latency_p95_s) * args.utilization_target

    traffic_profile = load_json(Path(args.traffic_profile)) if args.traffic_profile else None
    line_profiles = normalize_line_profiles(dataset, line_ids, multipliers, traffic_profile, default_base_wps)
    line_ids = [x["line_id"] for x in line_profiles]

    currency = str((traffic_profile or {}).get("currency", "USD"))
    platform_overhead_month = float((traffic_profile or {}).get("platform_overhead_month", args.platform_overhead_month))
    pressure_base_wps = sum(float(x["base_wps"]) for x in line_profiles) if traffic_profile else default_base_wps

    pressure_rows: list[dict[str, Any]] = []
    for m in multipliers:
        target_wps = pressure_base_wps * m
        instances = int(max(1, math.ceil(target_wps / max(throughput_per_instance, 1e-9))))
        pressure_rows.append(
            {
                "peak_multiplier": m,
                "target_wps": target_wps,
                "required_instances": instances,
                "cpu_cores_total": instances * args.instance_cpu_cores,
                "memory_gb_total": instances * args.instance_memory_gb,
            }
        )

    line_capacity_rows: list[dict[str, Any]] = []
    for row in line_profiles:
        target_wps = float(row["base_wps"]) * float(row["peak_multiplier"])
        instances = int(max(1, math.ceil(target_wps / max(throughput_per_instance, 1e-9))))
        line_capacity_rows.append(
            {
                "line_id": row["line_id"],
                "line_name": row["line_name"],
                "resource_tier": row["resource_tier"],
                "base_wps": row["base_wps"],
                "peak_multiplier": row["peak_multiplier"],
                "target_wps": target_wps,
                "required_instances": instances,
                "cpu_cores_total": instances * args.instance_cpu_cores,
                "memory_gb_total": instances * args.instance_memory_gb,
            }
        )

    total_instances = sum(int(x["required_instances"]) for x in line_capacity_rows)
    total_cpu = total_instances * args.instance_cpu_cores
    total_mem = total_instances * args.instance_memory_gb
    monthly_compute = total_cpu * args.price_per_core_month + total_mem * args.price_per_gb_month
    annual_budget = monthly_compute * 12.0 + platform_overhead_month * 12.0

    rollout_template = {
        "scenario": "metro_predictive_ops",
        "traffic_profile_mode": "line_profile" if traffic_profile else "uniform_base_wps",
        "defaults": {
            "model_stage": "prod",
            "threshold_strategy": "static_q0999",
            "stream_connector": "kafka",
            "batch_engine": "spark",
            "stream_engine": "flink",
        },
        "resource_profile": {
            "instance_cpu_cores": args.instance_cpu_cores,
            "instance_memory_gb": args.instance_memory_gb,
        },
        "pricing": {
            "price_per_core_month": args.price_per_core_month,
            "price_per_gb_month": args.price_per_gb_month,
            "platform_overhead_month": platform_overhead_month,
            "currency": currency,
        },
    }
    write_yaml(output_dir / "rollout-template.yaml", rollout_template)

    line_configs = []
    for row in line_profiles:
        line_id = row["line_id"]
        cfg = {
            "line_id": row["line_id"],
            "line_name": row["line_name"],
            "dataset_dir": row["dataset_dir"],
            "model_stage": "prod",
            "threshold_strategy": "static_q0999",
            "stream_topic": f"metro.{line_id}.signal.stream",
            "event_topic": f"metro.{line_id}.anomaly.events",
            "resource_tier": row["resource_tier"],
        }
        write_yaml(output_dir / f"rollout-{line_id}.yaml", cfg)
        line_configs.append(cfg)

    write_json(
        output_dir / "traffic-profile-normalized.json",
        {
            "timestamp": now_utc(),
            "traffic_profile_source": str(args.traffic_profile or ""),
            "line_count": len(line_profiles),
            "lines": line_profiles,
        },
    )

    write_json(
        output_dir / "line-rollout-validation.json",
        {
            "timestamp": now_utc(),
            "target_line_count": len(line_ids),
            "validated_line_count": len(line_configs),
            "validated": len(line_configs) >= 2,
            "line_ids": [x["line_id"] for x in line_configs],
        },
    )

    write_json(
        output_dir / "pressure-test-report.json",
        {
            "timestamp": now_utc(),
            "base_window_per_sec": pressure_base_wps,
            "latency_p95_ms": latency_p95_ms,
            "utilization_target": args.utilization_target,
            "rows": pressure_rows,
        },
    )

    write_json(
        output_dir / "line-capacity-plan.json",
        {
            "timestamp": now_utc(),
            "throughput_per_instance": throughput_per_instance,
            "instance_cpu_cores": args.instance_cpu_cores,
            "instance_memory_gb": args.instance_memory_gb,
            "rows": line_capacity_rows,
            "totals": {
                "required_instances": total_instances,
                "cpu_cores_total": total_cpu,
                "memory_gb_total": total_mem,
            },
        },
    )

    worst_pressure = sorted(pressure_rows, key=lambda x: x["peak_multiplier"], reverse=True)[0]
    write_json(
        output_dir / "annual-budget-estimate.json",
        {
            "timestamp": now_utc(),
            "capacity_basis": "line_peak_concurrency",
            "worst_pressure_multiplier": worst_pressure["peak_multiplier"],
            "monthly_compute_cost": monthly_compute,
            "monthly_platform_overhead": platform_overhead_month,
            "annual_budget_estimate": annual_budget,
            "currency": currency,
        },
    )

    summary = {
        "timestamp": now_utc(),
        "traffic_profile": str(args.traffic_profile or ""),
        "dataset_summary": str(args.dataset_summary),
        "stream_summary": str(args.stream_summary),
        "output_dir": str(output_dir),
        "line_count": len(line_ids),
        "line_ids": line_ids,
        "base_wps": pressure_base_wps,
        "latency_p95_ms": latency_p95_ms,
        "total_required_instances": total_instances,
        "annual_budget_estimate": annual_budget,
        "currency": currency,
    }
    write_json(output_dir / "rollout-capacity-summary.json", summary)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
