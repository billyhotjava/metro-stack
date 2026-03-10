#!/usr/bin/env python3
"""Run offline window scoring and aggregate alert events for metro data."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from metro_mlops.models.lstm_autoencoder import LSTMAutoEncoder


@dataclass
class WindowRecord:
    window_id: int
    start_idx: int
    end_idx: int
    split: str
    start_time: str
    end_time: str


@dataclass
class AlertEvent:
    event_id: int
    start_window_id: int
    end_window_id: int
    start_idx: int
    end_idx: int
    start_time: str
    end_time: str
    window_count: int
    max_score: float
    mean_score: float
    severity: str


class WindowDataset(Dataset):
    def __init__(self, matrix: np.ndarray, windows: list[WindowRecord]) -> None:
        self.matrix = matrix
        self.windows = windows

    def __len__(self) -> int:
        return len(self.windows)

    def __getitem__(self, idx: int) -> torch.Tensor:
        w = self.windows[idx]
        arr = self.matrix[w.start_idx : w.end_idx + 1]
        return torch.from_numpy(arr.astype(np.float32))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Offline scoring and alert aggregation")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset dir")
    parser.add_argument("--model-dir", required=True, help="P0-03 model artifact dir")
    parser.add_argument("--output-dir", required=True, help="Output dir for scores/events")
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--split", choices=["all", "train", "valid"], default="valid")
    parser.add_argument("--threshold", type=float, default=None, help="Override threshold")
    parser.add_argument("--min-event-windows", type=int, default=2)
    parser.add_argument("--max-gap-windows", type=int, default=1)
    parser.add_argument("--severity-medium-ratio", type=float, default=1.5)
    parser.add_argument("--severity-high-ratio", type=float, default=2.0)
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_features_matrix(features_csv: Path, selected_features: list[str]) -> tuple[np.ndarray, list[str], list[str]]:
    with features_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.reader(fp)
        header = next(reader)
        if not header or header[0] != "TIME_POINT":
            raise ValueError("features.csv first column must be TIME_POINT")

        feature_cols = header[1:]
        idx_map = {name: i for i, name in enumerate(feature_cols)}

        selected_idx: list[int] = []
        missing: list[str] = []
        for feature in selected_features:
            if feature in idx_map:
                selected_idx.append(idx_map[feature])
            else:
                missing.append(feature)

        if missing:
            raise ValueError(f"Model features not found in dataset: {missing[:5]}")
        if not selected_idx:
            raise ValueError("No feature can be mapped from model to dataset")

        times: list[str] = []
        rows: list[list[float]] = []
        for row in reader:
            times.append(row[0].strip())
            values = row[1:]
            out_row: list[float] = []
            for i in selected_idx:
                cell = values[i].strip() if i < len(values) else ""
                out_row.append(float(cell) if cell != "" else float("nan"))
            rows.append(out_row)

    matrix = np.array(rows, dtype=np.float32)
    active = [feature_cols[i] for i in selected_idx]
    return matrix, active, times


def normalize_with_scaler(matrix: np.ndarray, mean: np.ndarray, std: np.ndarray) -> np.ndarray:
    if matrix.shape[1] != mean.shape[0] or matrix.shape[1] != std.shape[0]:
        raise ValueError("scaler dimension does not match feature dimension")
    safe_std = np.where(std < 1e-6, 1.0, std)
    filled = np.where(np.isnan(matrix), mean[np.newaxis, :], matrix)
    return ((filled - mean[np.newaxis, :]) / safe_std[np.newaxis, :]).astype(np.float32)


def load_windows(windows_jsonl: Path, split: str, times: list[str]) -> list[WindowRecord]:
    windows: list[WindowRecord] = []
    with windows_jsonl.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            item_split = str(item["split"])
            if split != "all" and item_split != split:
                continue

            start_idx = int(item["start_idx"])
            end_idx = int(item["end_idx"])
            if start_idx < 0 or end_idx >= len(times):
                raise ValueError(f"window index out of range: {start_idx}, {end_idx}")
            windows.append(
                WindowRecord(
                    window_id=int(item["window_id"]),
                    start_idx=start_idx,
                    end_idx=end_idx,
                    split=item_split,
                    start_time=times[start_idx],
                    end_time=times[end_idx],
                )
            )

    if not windows:
        raise ValueError(f"No windows loaded for split={split}")
    return windows


def mse_per_window(model: torch.nn.Module, loader: DataLoader, device: torch.device) -> list[float]:
    model.eval()
    scores: list[float] = []
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            recon = model(batch)
            err = torch.mean((recon - batch) ** 2, dim=(1, 2))
            scores.extend(err.detach().cpu().numpy().astype(float).tolist())
    return scores


def decide_severity(ratio: float, medium_ratio: float, high_ratio: float) -> str:
    if ratio >= high_ratio:
        return "high"
    if ratio >= medium_ratio:
        return "medium"
    return "low"


def aggregate_alert_events(
    windows: list[WindowRecord],
    scores: list[float],
    threshold: float,
    min_event_windows: int,
    max_gap_windows: int,
    medium_ratio: float,
    high_ratio: float,
) -> list[AlertEvent]:
    alerts = []
    for idx, (w, s) in enumerate(zip(windows, scores)):
        if s >= threshold:
            alerts.append((idx, w, s))
    if not alerts:
        return []

    events: list[AlertEvent] = []
    current: list[tuple[int, WindowRecord, float]] = [alerts[0]]

    def flush_group(group: list[tuple[int, WindowRecord, float]]) -> None:
        if len(group) < min_event_windows:
            return
        first_w = group[0][1]
        last_w = group[-1][1]
        score_vals = [x[2] for x in group]
        max_score = float(max(score_vals))
        mean_score = float(np.mean(np.array(score_vals, dtype=np.float64)))
        ratio = max_score / max(threshold, 1e-12)
        events.append(
            AlertEvent(
                event_id=len(events) + 1,
                start_window_id=first_w.window_id,
                end_window_id=last_w.window_id,
                start_idx=first_w.start_idx,
                end_idx=last_w.end_idx,
                start_time=first_w.start_time,
                end_time=last_w.end_time,
                window_count=len(group),
                max_score=max_score,
                mean_score=mean_score,
                severity=decide_severity(ratio, medium_ratio, high_ratio),
            )
        )

    for item in alerts[1:]:
        prev_ordinal = current[-1][0]
        next_ordinal = item[0]
        if next_ordinal - prev_ordinal <= max_gap_windows + 1:
            current.append(item)
            continue
        flush_group(current)
        current = [item]

    flush_group(current)
    return events


def write_window_scores(path: Path, windows: list[WindowRecord], scores: list[float], threshold: float) -> None:
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "window_id",
                "split",
                "start_idx",
                "end_idx",
                "start_time",
                "end_time",
                "score",
                "is_alert",
            ]
        )
        for w, s in zip(windows, scores):
            writer.writerow(
                [
                    w.window_id,
                    w.split,
                    w.start_idx,
                    w.end_idx,
                    w.start_time,
                    w.end_time,
                    f"{s:.10g}",
                    1 if s >= threshold else 0,
                ]
            )


def write_events(path_csv: Path, path_jsonl: Path, events: list[AlertEvent]) -> None:
    with path_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "event_id",
                "start_window_id",
                "end_window_id",
                "start_idx",
                "end_idx",
                "start_time",
                "end_time",
                "window_count",
                "max_score",
                "mean_score",
                "severity",
            ]
        )
        for e in events:
            writer.writerow(
                [
                    e.event_id,
                    e.start_window_id,
                    e.end_window_id,
                    e.start_idx,
                    e.end_idx,
                    e.start_time,
                    e.end_time,
                    e.window_count,
                    f"{e.max_score:.10g}",
                    f"{e.mean_score:.10g}",
                    e.severity,
                ]
            )

    with path_jsonl.open("w", encoding="utf-8") as fp:
        for e in events:
            fp.write(json.dumps(e.__dict__, ensure_ascii=False))
            fp.write("\n")


def main() -> int:
    args = parse_args()
    dataset_dir = Path(args.dataset_dir)
    model_dir = Path(args.model_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    model_ckpt = torch.load(model_dir / "model.pt", map_location="cpu")
    scaler = load_json(model_dir / "scaler.json")
    metrics = load_json(model_dir / "training-metrics.json")
    dataset_summary = {}
    dataset_summary_path = dataset_dir / "dataset-summary.json"
    if dataset_summary_path.exists():
        dataset_summary = load_json(dataset_summary_path)

    model_features = list(model_ckpt.get("features", []))
    if not model_features:
        raise SystemExit("model.pt has no feature list")

    matrix_raw, active_features, times = load_features_matrix(dataset_dir / "features.csv", model_features)
    if active_features != model_features:
        raise SystemExit("Feature order mismatch between model and dataset")

    mean = np.array(scaler["mean"], dtype=np.float32)
    std = np.array(scaler["std"], dtype=np.float32)
    matrix_norm = normalize_with_scaler(matrix_raw, mean, std)

    windows = load_windows(dataset_dir / "windows.jsonl", args.split, times)
    ds = WindowDataset(matrix_norm, windows)
    loader = DataLoader(ds, batch_size=args.batch_size, shuffle=False, drop_last=False)

    device = torch.device("cuda" if args.device == "cuda" and torch.cuda.is_available() else "cpu")
    model = LSTMAutoEncoder(
        input_size=int(model_ckpt["input_size"]),
        hidden_size=int(model_ckpt["hidden_size"]),
        latent_size=int(model_ckpt["latent_size"]),
        num_layers=int(model_ckpt["num_layers"]),
        bidirectional=bool(model_ckpt.get("bidirectional", False)),
    ).to(device)
    model.load_state_dict(model_ckpt["state_dict"])

    scores = mse_per_window(model, loader, device)

    threshold = args.threshold
    if threshold is None:
        threshold = float(metrics["threshold"])
    threshold = float(threshold)

    events = aggregate_alert_events(
        windows=windows,
        scores=scores,
        threshold=threshold,
        min_event_windows=args.min_event_windows,
        max_gap_windows=args.max_gap_windows,
        medium_ratio=args.severity_medium_ratio,
        high_ratio=args.severity_high_ratio,
    )

    write_window_scores(out_dir / "window-scores.csv", windows, scores, threshold)
    write_events(out_dir / "alert-events.csv", out_dir / "alert-events.jsonl", events)

    threshold_version = "manual_override" if args.threshold is not None else "static_quantile_q995_from_training"
    severity_counter = {"low": 0, "medium": 0, "high": 0}
    for item in events:
        severity_counter[item.severity] += 1

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "dataset_dir": str(dataset_dir),
        "dataset_id": dataset_summary.get("dataset_id", ""),
        "dataset_config_hash": dataset_summary.get("config_hash", ""),
        "model_dir": str(model_dir),
        "model_run_id": metrics.get("run_id", ""),
        "output_dir": str(out_dir),
        "device": str(device),
        "split": args.split,
        "window_count": len(windows),
        "alert_window_count": int(sum(1 for s in scores if s >= threshold)),
        "event_count": len(events),
        "threshold": threshold,
        "threshold_version": threshold_version,
        "min_event_windows": args.min_event_windows,
        "max_gap_windows": args.max_gap_windows,
        "severity_medium_ratio": args.severity_medium_ratio,
        "severity_high_ratio": args.severity_high_ratio,
        "score_mean": float(np.mean(np.array(scores, dtype=np.float64))),
        "score_p95": float(np.quantile(np.array(scores, dtype=np.float64), 0.95)),
        "score_p99": float(np.quantile(np.array(scores, dtype=np.float64), 0.99)),
        "severity_count": severity_counter,
    }

    with (out_dir / "scoring-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    run_config = vars(args).copy()
    run_config["resolved_threshold"] = threshold
    with (out_dir / "run-config.json").open("w", encoding="utf-8") as fp:
        json.dump(run_config, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
