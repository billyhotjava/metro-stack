#!/usr/bin/env python3
"""Rolling no-label tuning across multiple scoring runs."""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from metro_mlops.thresholds.no_label_tuning import (
    evaluate_candidate,
    load_json,
    load_train_scores,
    load_window_scores,
    parse_float_csv,
    parse_int_csv,
)


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def default_pack_root() -> Path:
    value = os.getenv("METRO_PACK_ROOT", "").strip()
    if value:
        return Path(value).resolve()
    return Path(__file__).resolve().parents[4]


def default_artifact_root() -> Path:
    value = os.getenv("METRO_ARTIFACT_ROOT", "").strip()
    if value:
        return Path(value).resolve()
    return default_pack_root() / "runtime" / "artifacts"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rolling no-label tuning")
    parser.add_argument(
        "--scoring-root",
        default=str(default_artifact_root() / "p0-04"),
        help="Root dir containing p0-04 run dirs",
    )
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--repo-root", default=str(default_pack_root()))
    parser.add_argument("--lookback-runs", type=int, default=10)
    parser.add_argument("--min-runs", type=int, default=2)
    parser.add_argument("--threshold-quantiles", default="0.99,0.995,0.997,0.999,0.9995")
    parser.add_argument("--min-event-windows-list", default="2,3,4")
    parser.add_argument("--max-gap-windows-list", default="0,1,2")
    parser.add_argument("--target-alert-ratio", type=float, default=0.02)
    parser.add_argument("--target-events-per-hour", type=float, default=0.5)
    parser.add_argument("--stability-weight", type=float, default=0.2)
    return parser.parse_args()


def resolve_model_dir(repo_root: Path, model_dir: str) -> Path:
    p = Path(model_dir)
    if p.is_absolute():
        return p
    return repo_root / p


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, obj: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fp:
        json.dump(obj, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def list_scoring_runs(scoring_root: Path, lookback_runs: int) -> list[Path]:
    if not scoring_root.exists():
        return []
    dirs = [p for p in scoring_root.iterdir() if p.is_dir()]
    dirs.sort(key=lambda p: p.name)
    return dirs[-lookback_runs:] if lookback_runs > 0 else dirs


def run_id(path: Path) -> str:
    return path.name


def main() -> int:
    args = parse_args()

    scoring_root = Path(args.scoring_root)
    output_dir = Path(args.output_dir)
    repo_root = Path(args.repo_root)
    output_dir.mkdir(parents=True, exist_ok=True)

    quantiles = parse_float_csv(args.threshold_quantiles)
    min_event_windows_list = parse_int_csv(args.min_event_windows_list)
    max_gap_windows_list = parse_int_csv(args.max_gap_windows_list)

    scoring_runs = list_scoring_runs(scoring_root, args.lookback_runs)
    valid_runs: list[dict[str, Any]] = []

    for run_dir in scoring_runs:
        summary_path = run_dir / "scoring-summary.json"
        windows_path = run_dir / "window-scores.csv"
        if not summary_path.exists() or not windows_path.exists():
            continue

        try:
            scoring_summary = load_json(summary_path)
            windows = load_window_scores(windows_path)
        except Exception:
            continue

        model_dir_str = str(scoring_summary.get("model_dir", "")).strip()
        train_scores: list[float] = []
        model_dir_abs = Path()
        if model_dir_str:
            model_dir_abs = resolve_model_dir(repo_root, model_dir_str)
            train_scores = load_train_scores(model_dir_abs / "train-scores.csv")

        score_ref = np.array(train_scores if train_scores else [w.score for w in windows], dtype=np.float64)
        valid_runs.append(
            {
                "run_dir": run_dir,
                "run_id": run_id(run_dir),
                "summary": scoring_summary,
                "windows": windows,
                "score_ref": score_ref,
                "model_dir": model_dir_str,
            }
        )

    if len(valid_runs) < args.min_runs:
        raise SystemExit(
            f"Not enough valid scoring runs for rolling tuning: {len(valid_runs)} < {args.min_runs}"
        )

    # Per-run candidate rows
    per_run_rows: list[dict[str, Any]] = []
    aggregate_map: dict[tuple[float, int, int], list[dict[str, Any]]] = {}

    for run in valid_runs:
        score_ref = run["score_ref"]
        windows = run["windows"]
        run_name = run["run_id"]

        for q in quantiles:
            threshold = float(np.quantile(score_ref, q))
            for min_event_windows in min_event_windows_list:
                for max_gap_windows in max_gap_windows_list:
                    item = evaluate_candidate(
                        windows=windows,
                        threshold=threshold,
                        threshold_quantile=q,
                        min_event_windows=min_event_windows,
                        max_gap_windows=max_gap_windows,
                        target_alert_ratio=args.target_alert_ratio,
                        target_events_per_hour=args.target_events_per_hour,
                    )
                    item["run_id"] = run_name
                    per_run_rows.append(item)

                    key = (q, min_event_windows, max_gap_windows)
                    aggregate_map.setdefault(key, []).append(item)

    write_csv(output_dir / "per-run-candidates.csv", per_run_rows)

    aggregate_rows: list[dict[str, Any]] = []
    for key, rows in aggregate_map.items():
        q, min_event_windows, max_gap_windows = key
        objectives = [float(x["objective_score"]) for x in rows]
        alert_ratios = [float(x["alert_ratio"]) for x in rows]
        events_per_hour = [float(x["events_per_hour"]) for x in rows]

        mean_obj = float(statistics.fmean(objectives))
        std_obj = float(statistics.pstdev(objectives)) if len(objectives) > 1 else 0.0
        mean_alert_ratio = float(statistics.fmean(alert_ratios))
        mean_events_per_hour = float(statistics.fmean(events_per_hour))

        stable_score = mean_obj + args.stability_weight * std_obj
        aggregate_rows.append(
            {
                "threshold_quantile": q,
                "min_event_windows": min_event_windows,
                "max_gap_windows": max_gap_windows,
                "run_count": len(rows),
                "mean_objective_score": mean_obj,
                "std_objective_score": std_obj,
                "stable_objective_score": stable_score,
                "mean_alert_ratio": mean_alert_ratio,
                "mean_events_per_hour": mean_events_per_hour,
            }
        )

    aggregate_rows.sort(key=lambda x: x["stable_objective_score"])
    write_csv(output_dir / "aggregate-candidates.csv", aggregate_rows)

    best_agg = aggregate_rows[0]
    latest_run = valid_runs[-1]
    latest_summary = latest_run["summary"]
    latest_score_ref = latest_run["score_ref"]
    latest_threshold = float(np.quantile(latest_score_ref, float(best_agg["threshold_quantile"])))

    stable_recommended = {
        "threshold_quantile": float(best_agg["threshold_quantile"]),
        "threshold": latest_threshold,
        "min_event_windows": int(best_agg["min_event_windows"]),
        "max_gap_windows": int(best_agg["max_gap_windows"]),
        "stable_objective_score": float(best_agg["stable_objective_score"]),
        "mean_objective_score": float(best_agg["mean_objective_score"]),
        "std_objective_score": float(best_agg["std_objective_score"]),
    }

    dataset_dir = str(latest_summary.get("dataset_dir", ""))
    model_dir = str(latest_summary.get("model_dir", ""))
    apply_cmd = (
        f'THRESHOLD={stable_recommended["threshold"]:.10g} '
        f'MIN_EVENT_WINDOWS={stable_recommended["min_event_windows"]} '
        f'MAX_GAP_WINDOWS={stable_recommended["max_gap_windows"]} '
        f'bash source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh "{dataset_dir}" "{model_dir}"'
    )

    (output_dir / "apply-stable-config.sh").write_text(
        "#!/usr/bin/env bash\nset -euo pipefail\n" + apply_cmd + "\n",
        encoding="utf-8",
    )

    summary = {
        "timestamp": now_utc(),
        "scoring_root": str(scoring_root),
        "lookback_runs": args.lookback_runs,
        "min_runs": args.min_runs,
        "used_run_count": len(valid_runs),
        "used_runs": [str(x["run_dir"]) for x in valid_runs],
        "target_alert_ratio": args.target_alert_ratio,
        "target_events_per_hour": args.target_events_per_hour,
        "stability_weight": args.stability_weight,
        "stable_recommended": stable_recommended,
        "latest_run": str(latest_run["run_dir"]),
        "apply_command": apply_cmd,
    }

    write_json(output_dir / "rolling-tuning-summary.json", summary)
    write_json(output_dir / "rolling-best-config.json", {"timestamp": now_utc(), "recommended": stable_recommended})

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
