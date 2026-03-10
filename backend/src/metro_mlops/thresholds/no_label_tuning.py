#!/usr/bin/env python3
"""No-label threshold/event tuning for metro anomaly scoring outputs."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


@dataclass
class WindowScore:
    ordinal: int
    window_id: int
    start_time: str
    score: float


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="No-label tuning for threshold and event aggregation")
    parser.add_argument("--scoring-dir", required=True, help="Path to p0-04 scoring output dir")
    parser.add_argument("--model-dir", default="", help="Path to p0-03 model dir (for train-scores.csv)")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--threshold-quantiles", default="0.99,0.995,0.997,0.999,0.9995")
    parser.add_argument("--min-event-windows-list", default="2,3,4")
    parser.add_argument("--max-gap-windows-list", default="0,1,2")
    parser.add_argument("--target-alert-ratio", type=float, default=0.02)
    parser.add_argument("--target-events-per-hour", type=float, default=0.5)
    parser.add_argument("--max-candidates", type=int, default=200)
    return parser.parse_args()


def parse_float_csv(value: str) -> list[float]:
    return [float(x.strip()) for x in value.split(",") if x.strip()]


def parse_int_csv(value: str) -> list[int]:
    return [int(x.strip()) for x in value.split(",") if x.strip()]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_window_scores(path: Path) -> list[WindowScore]:
    out: list[WindowScore] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for idx, row in enumerate(reader):
            out.append(
                WindowScore(
                    ordinal=idx,
                    window_id=int(row["window_id"]),
                    start_time=row["start_time"],
                    score=float(row["score"]),
                )
            )
    if not out:
        raise ValueError(f"No window scores loaded from {path}")
    return out


def load_train_scores(path: Path) -> list[float]:
    if not path.exists():
        return []
    scores: list[float] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            scores.append(float(row["score"]))
    return scores


def to_hour_bucket(ts: str) -> str:
    dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S")
    return dt.strftime("%Y-%m-%dT%H:00:00")


def coverage_hours(windows: list[WindowScore]) -> float:
    t0 = datetime.strptime(windows[0].start_time, "%Y-%m-%dT%H:%M:%S")
    t1 = datetime.strptime(windows[-1].start_time, "%Y-%m-%dT%H:%M:%S")
    return max((t1 - t0).total_seconds() / 3600.0, 1.0)


def aggregate_events(windows: list[WindowScore], threshold: float, min_event_windows: int, max_gap_windows: int) -> list[int]:
    alerts = [w for w in windows if w.score >= threshold]
    if not alerts:
        return []

    event_sizes: list[int] = []
    current: list[WindowScore] = [alerts[0]]

    def flush(group: list[WindowScore]) -> None:
        if len(group) >= min_event_windows:
            event_sizes.append(len(group))

    for item in alerts[1:]:
        prev = current[-1]
        if item.ordinal - prev.ordinal <= max_gap_windows + 1:
            current.append(item)
        else:
            flush(current)
            current = [item]

    flush(current)
    return event_sizes


def hourly_alert_ratio(windows: list[WindowScore], threshold: float) -> tuple[float, float]:
    total_by_hour: dict[str, int] = {}
    alert_by_hour: dict[str, int] = {}

    for w in windows:
        hour = to_hour_bucket(w.start_time)
        total_by_hour[hour] = total_by_hour.get(hour, 0) + 1
        if w.score >= threshold:
            alert_by_hour[hour] = alert_by_hour.get(hour, 0) + 1

    ratios: list[float] = []
    for hour, total in total_by_hour.items():
        ratios.append(alert_by_hour.get(hour, 0) / max(total, 1))

    mean_ratio = float(statistics.fmean(ratios)) if ratios else 0.0
    if len(ratios) <= 1 or mean_ratio <= 0:
        return mean_ratio, 0.0
    std_ratio = float(statistics.pstdev(ratios))
    cv = std_ratio / mean_ratio
    return mean_ratio, cv


def evaluate_candidate(
    windows: list[WindowScore],
    threshold: float,
    threshold_quantile: float,
    min_event_windows: int,
    max_gap_windows: int,
    target_alert_ratio: float,
    target_events_per_hour: float,
) -> dict[str, Any]:
    alert_window_count = sum(1 for w in windows if w.score >= threshold)
    window_count = len(windows)
    alert_ratio = alert_window_count / max(window_count, 1)

    event_sizes = aggregate_events(windows, threshold, min_event_windows, max_gap_windows)
    event_count = len(event_sizes)
    hours = coverage_hours(windows)
    events_per_hour = event_count / max(hours, 1e-9)

    _, alert_ratio_cv = hourly_alert_ratio(windows, threshold)

    penalty_alert = abs(alert_ratio - target_alert_ratio) / max(target_alert_ratio, 1e-9)
    penalty_events = abs(events_per_hour - target_events_per_hour) / max(target_events_per_hour, 1e-9)
    penalty_stability = alert_ratio_cv
    penalty_sparse = 2.0 if alert_window_count == 0 else 0.0

    objective = 0.5 * penalty_alert + 0.3 * penalty_events + 0.2 * penalty_stability + penalty_sparse

    return {
        "threshold_quantile": threshold_quantile,
        "threshold": threshold,
        "min_event_windows": min_event_windows,
        "max_gap_windows": max_gap_windows,
        "window_count": window_count,
        "alert_window_count": alert_window_count,
        "alert_ratio": alert_ratio,
        "event_count": event_count,
        "events_per_hour": events_per_hour,
        "median_event_windows": float(statistics.median(event_sizes)) if event_sizes else 0.0,
        "max_event_windows": max(event_sizes) if event_sizes else 0,
        "alert_ratio_cv": alert_ratio_cv,
        "objective_score": objective,
    }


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


def main() -> int:
    args = parse_args()

    scoring_dir = Path(args.scoring_dir)
    model_dir = Path(args.model_dir) if args.model_dir else Path()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scoring_summary = load_json(scoring_dir / "scoring-summary.json")
    windows = load_window_scores(scoring_dir / "window-scores.csv")

    quantiles = parse_float_csv(args.threshold_quantiles)
    min_event_windows_list = parse_int_csv(args.min_event_windows_list)
    max_gap_windows_list = parse_int_csv(args.max_gap_windows_list)

    if not quantiles:
        raise ValueError("threshold-quantiles is empty")

    train_scores: list[float] = []
    if args.model_dir:
        train_scores = load_train_scores(model_dir / "train-scores.csv")

    score_ref = np.array(train_scores if train_scores else [w.score for w in windows], dtype=np.float64)
    candidates: list[dict[str, Any]] = []

    for q in quantiles:
        threshold = float(np.quantile(score_ref, q))
        for min_event_windows in min_event_windows_list:
            for max_gap_windows in max_gap_windows_list:
                candidates.append(
                    evaluate_candidate(
                        windows=windows,
                        threshold=threshold,
                        threshold_quantile=q,
                        min_event_windows=min_event_windows,
                        max_gap_windows=max_gap_windows,
                        target_alert_ratio=args.target_alert_ratio,
                        target_events_per_hour=args.target_events_per_hour,
                    )
                )

    candidates.sort(key=lambda x: x["objective_score"])
    if args.max_candidates > 0:
        candidates = candidates[: args.max_candidates]

    best = candidates[0]

    write_csv(out_dir / "candidate-results.csv", candidates)
    write_json(out_dir / "top-candidates.json", {"timestamp": now_utc(), "rows": candidates[:10]})

    best_config = {
        "timestamp": now_utc(),
        "scoring_dir": str(scoring_dir),
        "model_dir": str(model_dir) if args.model_dir else "",
        "dataset_dir": str(scoring_summary.get("dataset_dir", "")),
        "recommended": best,
    }
    write_json(out_dir / "best-config.json", best_config)

    dataset_dir = str(scoring_summary.get("dataset_dir", ""))
    model_dir_str = str(scoring_summary.get("model_dir", ""))
    apply_cmd = (
        f'THRESHOLD={best["threshold"]:.10g} MIN_EVENT_WINDOWS={best["min_event_windows"]} '
        f'MAX_GAP_WINDOWS={best["max_gap_windows"]} '
        f'bash source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh "{dataset_dir}" "{model_dir_str}"'
    )
    (out_dir / "apply-best-config.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + apply_cmd + "\n", encoding="utf-8")

    summary = {
        "timestamp": now_utc(),
        "scoring_dir": str(scoring_dir),
        "candidate_count": len(candidates),
        "quantiles": quantiles,
        "min_event_windows_list": min_event_windows_list,
        "max_gap_windows_list": max_gap_windows_list,
        "target_alert_ratio": args.target_alert_ratio,
        "target_events_per_hour": args.target_events_per_hour,
        "best": best,
        "apply_command": apply_cmd,
    }
    write_json(out_dir / "tuning-summary.json", summary)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
