#!/usr/bin/env python3
"""Generate root-cause candidates and feature attribution for alert events."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Root cause explanation for metro events")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--events-csv", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--topk", type=int, default=5)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_windows(path: Path) -> dict[int, tuple[int, int]]:
    out: dict[int, tuple[int, int]] = {}
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            out[int(item["window_id"])] = (int(item["start_idx"]), int(item["end_idx"]))
    return out


def load_events(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            rows.append({k: row[k] for k in row})
    return rows


def load_feature_matrix(features_csv: Path, selected_features: list[str]) -> np.ndarray:
    with features_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.reader(fp)
        header = next(reader)
        if not header or header[0] != "TIME_POINT":
            raise ValueError("features.csv first column must be TIME_POINT")
        all_features = header[1:]
        idx_map = {name: i for i, name in enumerate(all_features)}
        selected_idx = [idx_map[f] for f in selected_features if f in idx_map]
        if len(selected_idx) != len(selected_features):
            missing = sorted(set(selected_features) - set(idx_map.keys()))
            raise ValueError(f"selected features missing in features.csv: {missing[:5]}")

        rows: list[list[float]] = []
        for row in reader:
            vals = row[1:]
            out = []
            for i in selected_idx:
                cell = vals[i].strip() if i < len(vals) else ""
                out.append(float(cell) if cell else float("nan"))
            rows.append(out)

    return np.array(rows, dtype=np.float64)


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset_dir = Path(args.dataset_dir)
    model_dir = Path(args.model_dir)

    events = load_events(Path(args.events_csv))
    if not events:
        raise SystemExit("No events found")

    windows = load_windows(dataset_dir / "windows.jsonl")
    scaler = load_json(model_dir / "scaler.json")
    features = scaler["features"]
    mean = np.array(scaler["mean"], dtype=np.float64)
    std = np.array(scaler["std"], dtype=np.float64)
    std = np.where(std < 1e-6, 1.0, std)

    matrix = load_feature_matrix(dataset_dir / "features.csv", features)
    matrix = np.where(np.isnan(matrix), mean[np.newaxis, :], matrix)
    z = np.abs((matrix - mean[np.newaxis, :]) / std[np.newaxis, :])

    explanation_rows = []
    for row in events:
        event_id = int(row["event_id"])
        start_window_id = int(row["start_window_id"])
        end_window_id = int(row["end_window_id"])

        if start_window_id not in windows or end_window_id not in windows:
            continue

        start_idx = windows[start_window_id][0]
        end_idx = windows[end_window_id][1]
        if end_idx < start_idx:
            continue

        segment = z[start_idx : end_idx + 1]
        contrib = np.mean(segment, axis=0)
        order = np.argsort(-contrib)
        top_idx = order[: args.topk]

        top_features = [features[i] for i in top_idx]
        top_contrib = [float(contrib[i]) for i in top_idx]
        top_pairs = [f"{f}:{c:.4f}" for f, c in zip(top_features, top_contrib)]

        prefixes = [f.split(":", 1)[0] for f in top_features]
        root_cause_group = prefixes[0] if prefixes else "unknown"

        explanation_rows.append(
            {
                "event_id": event_id,
                "start_window_id": start_window_id,
                "end_window_id": end_window_id,
                "severity": row.get("severity", ""),
                "root_cause_group": root_cause_group,
                "top_features": ",".join(top_features),
                "top_feature_contributions": ",".join(top_pairs),
                "start_time": row.get("start_time", ""),
                "end_time": row.get("end_time", ""),
            }
        )

    csv_path = output_dir / "event-root-cause.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(explanation_rows[0].keys()))
        writer.writeheader()
        writer.writerows(explanation_rows)

    with (output_dir / "event-root-cause.jsonl").open("w", encoding="utf-8") as fp:
        for row in explanation_rows:
            fp.write(json.dumps(row, ensure_ascii=False) + "\n")

    summary = {
        "timestamp": now_utc(),
        "dataset_dir": str(dataset_dir),
        "model_dir": str(model_dir),
        "events_csv": args.events_csv,
        "output_dir": str(output_dir),
        "event_count": len(explanation_rows),
        "topk": args.topk,
        "root_cause_group_counts": {},
    }
    for row in explanation_rows:
        g = row["root_cause_group"]
        summary["root_cause_group_counts"][g] = summary["root_cause_group_counts"].get(g, 0) + 1

    with (output_dir / "root-cause-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
