#!/usr/bin/env python3
"""Simulate Flink-like streaming scoring and alert output for metro data."""

from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

from metro_mlops.models.lstm_autoencoder import LSTMAutoEncoder


@dataclass
class WindowRecord:
    window_id: int
    start_idx: int
    end_idx: int
    split: str
    start_time: str
    end_time: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulate Flink stream scoring")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset dir")
    parser.add_argument("--model-dir", required=True, help="P0-03 model artifact dir")
    parser.add_argument("--output-dir", required=True, help="Output dir for streaming artifacts")
    parser.add_argument("--split", choices=["all", "train", "valid"], default="valid")
    parser.add_argument("--threshold", type=float, default=None, help="Override threshold")
    parser.add_argument("--threshold-config-file", default="", help="Optional threshold config json for hotload")
    parser.add_argument("--hotload-check-interval", type=int, default=20, help="Check threshold file every N windows")
    parser.add_argument("--emit-interval-ms", type=int, default=0, help="Sleep interval between records")
    parser.add_argument("--min-event-windows", type=int, default=2)
    parser.add_argument("--max-gap-windows", type=int, default=1)
    parser.add_argument("--severity-medium-ratio", type=float, default=1.5)
    parser.add_argument("--severity-high-ratio", type=float, default=2.0)
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_features_matrix(features_csv: Path, model_features: list[str]) -> tuple[np.ndarray, list[str], list[str]]:
    with features_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.reader(fp)
        header = next(reader)
        if not header or header[0] != "TIME_POINT":
            raise ValueError("features.csv first column must be TIME_POINT")

        feature_cols = header[1:]
        idx_map = {name: i for i, name in enumerate(feature_cols)}
        missing = [f for f in model_features if f not in idx_map]
        if missing:
            raise ValueError(f"Model features missing in dataset: {missing[:5]}")

        selected_idx = [idx_map[f] for f in model_features]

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
    return matrix, model_features, times


def normalize_with_scaler(matrix: np.ndarray, scaler_json: dict[str, Any]) -> np.ndarray:
    mean = np.array(scaler_json["mean"], dtype=np.float32)
    std = np.array(scaler_json["std"], dtype=np.float32)
    if matrix.shape[1] != mean.shape[0]:
        raise ValueError("Feature dim mismatch with scaler")
    safe_std = np.where(std < 1e-6, 1.0, std)
    filled = np.where(np.isnan(matrix), mean[np.newaxis, :], matrix)
    return ((filled - mean[np.newaxis, :]) / safe_std[np.newaxis, :]).astype(np.float32)


def load_windows(windows_jsonl: Path, times: list[str], split: str) -> list[WindowRecord]:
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

    windows.sort(key=lambda x: x.window_id)
    if not windows:
        raise ValueError(f"No windows for split={split}")
    return windows


def severity(score: float, threshold: float, medium_ratio: float, high_ratio: float) -> str:
    ratio = score / max(threshold, 1e-12)
    if ratio >= high_ratio:
        return "high"
    if ratio >= medium_ratio:
        return "medium"
    return "low"


def flush_event(
    buffer_records: list[dict[str, Any]],
    out_events: list[dict[str, Any]],
    min_event_windows: int,
    threshold: float,
    medium_ratio: float,
    high_ratio: float,
) -> None:
    if len(buffer_records) < min_event_windows:
        return
    first = buffer_records[0]
    last = buffer_records[-1]
    max_score = max(r["score"] for r in buffer_records)
    mean_score = float(np.mean(np.array([r["score"] for r in buffer_records], dtype=np.float64)))
    out_events.append(
        {
            "event_id": len(out_events) + 1,
            "start_window_id": first["window_id"],
            "end_window_id": last["window_id"],
            "start_idx": first["start_idx"],
            "end_idx": last["end_idx"],
            "start_time": first["start_time"],
            "end_time": last["end_time"],
            "window_count": len(buffer_records),
            "max_score": max_score,
            "mean_score": mean_score,
            "severity": severity(max_score, threshold, medium_ratio, high_ratio),
            "model_version": first["model_version"],
            "threshold_version": first["threshold_version"],
        }
    )


def main() -> int:
    args = parse_args()
    dataset_dir = Path(args.dataset_dir)
    model_dir = Path(args.model_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ckpt = torch.load(model_dir / "model.pt", map_location="cpu")
    scaler = load_json(model_dir / "scaler.json")
    metrics = load_json(model_dir / "training-metrics.json")

    model_features = list(ckpt.get("features", []))
    if not model_features:
        raise SystemExit("model.pt has no feature list")

    matrix_raw, _, times = load_features_matrix(dataset_dir / "features.csv", model_features)
    matrix_norm = normalize_with_scaler(matrix_raw, scaler)
    windows = load_windows(dataset_dir / "windows.jsonl", times, args.split)

    threshold = float(args.threshold) if args.threshold is not None else float(metrics["threshold"])
    threshold_version = "static_quantile_q995_from_training"
    threshold_config_file = Path(args.threshold_config_file) if args.threshold_config_file else None
    threshold_update_count = 0
    threshold_versions = {threshold_version}

    if threshold_config_file and threshold_config_file.exists():
        config = load_json(threshold_config_file)
        threshold = float(config.get("threshold", threshold))
        threshold_version = str(config.get("version", f"config_{threshold_config_file.name}"))
        threshold_versions.add(threshold_version)

    device = torch.device("cuda" if args.device == "cuda" and torch.cuda.is_available() else "cpu")
    model = LSTMAutoEncoder(
        input_size=int(ckpt["input_size"]),
        hidden_size=int(ckpt["hidden_size"]),
        latent_size=int(ckpt["latent_size"]),
        num_layers=int(ckpt["num_layers"]),
        bidirectional=bool(ckpt.get("bidirectional", False)),
    ).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    score_lines: list[dict[str, Any]] = []
    event_lines: list[dict[str, Any]] = []
    alert_buffer: list[dict[str, Any]] = []
    latency_ms_list: list[float] = []

    with torch.no_grad():
        for idx, record in enumerate(windows):
            if threshold_config_file and threshold_config_file.exists():
                if idx == 0 or (args.hotload_check_interval > 0 and idx % args.hotload_check_interval == 0):
                    config = load_json(threshold_config_file)
                    next_threshold = float(config.get("threshold", threshold))
                    next_version = str(config.get("version", threshold_version))
                    if next_threshold != threshold or next_version != threshold_version:
                        threshold = next_threshold
                        threshold_version = next_version
                        threshold_update_count += 1
                        threshold_versions.add(threshold_version)

            ingest_ts = datetime.now(timezone.utc)
            t0 = time.perf_counter()

            arr = matrix_norm[record.start_idx : record.end_idx + 1]
            x = torch.from_numpy(arr.astype(np.float32)).unsqueeze(0).to(device)
            recon = model(x)
            score = float(torch.mean((recon - x) ** 2).item())

            t1 = time.perf_counter()
            score_ts = datetime.now(timezone.utc)
            latency_ms = (t1 - t0) * 1000.0
            latency_ms_list.append(latency_ms)

            item = {
                "window_id": record.window_id,
                "split": record.split,
                "start_idx": record.start_idx,
                "end_idx": record.end_idx,
                "start_time": record.start_time,
                "end_time": record.end_time,
                "score": score,
                "threshold": threshold,
                "is_alert": score >= threshold,
                "ingest_ts": ingest_ts.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "score_ts": score_ts.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "latency_ms": latency_ms,
                "model_version": str(model_dir),
                "threshold_version": threshold_version,
            }
            score_lines.append(item)

            if item["is_alert"]:
                if not alert_buffer:
                    alert_buffer = [item]
                else:
                    if item["window_id"] - alert_buffer[-1]["window_id"] <= args.max_gap_windows + 1:
                        alert_buffer.append(item)
                    else:
                        flush_event(
                            alert_buffer,
                            event_lines,
                            args.min_event_windows,
                            threshold,
                            args.severity_medium_ratio,
                            args.severity_high_ratio,
                        )
                        alert_buffer = [item]

            if args.emit_interval_ms > 0:
                time.sleep(args.emit_interval_ms / 1000.0)

    flush_event(
        alert_buffer,
        event_lines,
        args.min_event_windows,
        threshold,
        args.severity_medium_ratio,
        args.severity_high_ratio,
    )

    score_path = output_dir / "stream-scores.jsonl"
    with score_path.open("w", encoding="utf-8") as fp:
        for row in score_lines:
            fp.write(json.dumps(row, ensure_ascii=False))
            fp.write("\n")

    event_path = output_dir / "stream-events.jsonl"
    with event_path.open("w", encoding="utf-8") as fp:
        for row in event_lines:
            fp.write(json.dumps(row, ensure_ascii=False))
            fp.write("\n")

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "dataset_dir": str(dataset_dir),
        "model_dir": str(model_dir),
        "output_dir": str(output_dir),
        "split": args.split,
        "window_count": len(score_lines),
        "alert_window_count": int(sum(1 for x in score_lines if x["is_alert"])),
        "event_count": len(event_lines),
        "threshold": threshold,
        "threshold_config_file": str(threshold_config_file) if threshold_config_file else "",
        "threshold_version": threshold_version,
        "threshold_versions_observed": sorted(threshold_versions),
        "threshold_update_count": threshold_update_count,
        "emit_interval_ms": args.emit_interval_ms,
        "latency_mean_ms": float(np.mean(np.array(latency_ms_list, dtype=np.float64))),
        "latency_p95_ms": float(np.quantile(np.array(latency_ms_list, dtype=np.float64), 0.95)),
        "latency_max_ms": float(np.max(np.array(latency_ms_list, dtype=np.float64))),
        "sla_target_ms": 60000,
        "sla_p95_pass": bool(float(np.quantile(np.array(latency_ms_list, dtype=np.float64), 0.95)) <= 60000),
    }

    with (output_dir / "stream-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    with (output_dir / "run-config.json").open("w", encoding="utf-8") as fp:
        json.dump(vars(args), fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
