#!/usr/bin/env python3
"""Bootstrap weak labels from scoring events and optional ops feedback."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


@dataclass
class EventLabel:
    event_id: int
    start_window_id: int
    end_window_id: int
    severity: str
    max_score: float
    mean_score: float
    weak_label: int
    confidence: float
    source: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bootstrap weak labels from scoring outputs")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset directory")
    parser.add_argument("--scoring-dir", required=True, help="P0-04 scoring output directory")
    parser.add_argument("--output-dir", required=True, help="Output directory for weak labels")
    parser.add_argument("--ops-feedback-jsonl", default="", help="Optional ops feedback jsonl")
    parser.add_argument("--normal-score-quantile", type=float, default=0.6)
    parser.add_argument("--positive-high-base", type=float, default=0.85)
    parser.add_argument("--positive-medium-base", type=float, default=0.7)
    parser.add_argument("--positive-low-base", type=float, default=0.55)
    parser.add_argument("--confirmed-boost", type=float, default=0.1)
    parser.add_argument("--ticketed-boost", type=float, default=0.05)
    parser.add_argument("--negative-base", type=float, default=0.65)
    return parser.parse_args()


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        return [dict(row) for row in reader]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_feedback(path: Path) -> dict[int, str]:
    state: dict[int, str] = {}
    if not path.exists():
        return state
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            event_id = int(item.get("event_id", 0))
            if event_id <= 0:
                continue
            status = str(item.get("status", "")).strip().lower()
            if not status and item.get("ticket_id"):
                status = "ticketed"
            if status:
                state[event_id] = status
    return state


def base_confidence(severity: str, args: argparse.Namespace) -> float:
    if severity == "high":
        return args.positive_high_base
    if severity == "medium":
        return args.positive_medium_base
    return args.positive_low_base


def main() -> int:
    args = parse_args()

    dataset_dir = Path(args.dataset_dir)
    scoring_dir = Path(args.scoring_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    window_scores_path = scoring_dir / "window-scores.csv"
    events_path = scoring_dir / "alert-events.csv"
    scoring_summary_path = scoring_dir / "scoring-summary.json"

    if not window_scores_path.exists() or not events_path.exists() or not scoring_summary_path.exists():
        raise SystemExit("scoring-dir must contain window-scores.csv, alert-events.csv and scoring-summary.json")

    window_rows = load_csv(window_scores_path)
    event_rows = load_csv(events_path)
    scoring_summary = load_json(scoring_summary_path)

    feedback_by_event: dict[int, str] = {}
    if args.ops_feedback_jsonl:
        feedback_by_event = load_feedback(Path(args.ops_feedback_jsonl))

    event_labels: list[EventLabel] = []
    window_event_map: dict[int, EventLabel] = {}

    for row in event_rows:
        event_id = int(row["event_id"])
        start_window_id = int(row["start_window_id"])
        end_window_id = int(row["end_window_id"])
        severity = row["severity"].strip().lower()
        max_score = float(row["max_score"])
        mean_score = float(row["mean_score"])

        confidence = base_confidence(severity, args)
        source = "scoring"
        feedback = feedback_by_event.get(event_id, "")
        if feedback == "confirmed":
            confidence += args.confirmed_boost
            source = "scoring+ops_confirmed"
        elif feedback == "ticketed":
            confidence += args.ticketed_boost
            source = "scoring+ops_ticketed"
        confidence = float(min(confidence, 0.99))

        event_label = EventLabel(
            event_id=event_id,
            start_window_id=start_window_id,
            end_window_id=end_window_id,
            severity=severity,
            max_score=max_score,
            mean_score=mean_score,
            weak_label=1,
            confidence=confidence,
            source=source,
        )
        event_labels.append(event_label)
        for window_id in range(start_window_id, end_window_id + 1):
            window_event_map[window_id] = event_label

    scores = np.array([float(x["score"]) for x in window_rows], dtype=np.float64)
    normal_cutoff = float(np.quantile(scores, args.normal_score_quantile))

    weak_window_rows = []
    positive_count = 0
    negative_count = 0
    unknown_count = 0

    for row in window_rows:
        window_id = int(row["window_id"])
        score = float(row["score"])
        split = row["split"]
        start_idx = int(row["start_idx"])
        end_idx = int(row["end_idx"])
        start_time = row["start_time"]
        end_time = row["end_time"]

        if window_id in window_event_map:
            event_label = window_event_map[window_id]
            weak_label = 1
            confidence = event_label.confidence
            source = event_label.source
            event_id = event_label.event_id
            positive_count += 1
        elif score <= normal_cutoff:
            weak_label = 0
            confidence = float(args.negative_base)
            source = "normal_quantile"
            event_id = 0
            negative_count += 1
        else:
            weak_label = -1
            confidence = 0.0
            source = "unlabeled"
            event_id = 0
            unknown_count += 1

        weak_window_rows.append(
            {
                "window_id": window_id,
                "split": split,
                "start_idx": start_idx,
                "end_idx": end_idx,
                "start_time": start_time,
                "end_time": end_time,
                "score": score,
                "event_id": event_id,
                "weak_label": weak_label,
                "confidence": round(confidence, 4),
                "source": source,
            }
        )

    window_out = output_dir / "weak-labels-window.csv"
    with window_out.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "window_id",
                "split",
                "start_idx",
                "end_idx",
                "start_time",
                "end_time",
                "score",
                "event_id",
                "weak_label",
                "confidence",
                "source",
            ],
        )
        writer.writeheader()
        for row in weak_window_rows:
            writer.writerow(row)

    events_out = output_dir / "weak-labels-event.csv"
    with events_out.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "event_id",
                "start_window_id",
                "end_window_id",
                "severity",
                "max_score",
                "mean_score",
                "weak_label",
                "confidence",
                "source",
            ]
        )
        for item in event_labels:
            writer.writerow(
                [
                    item.event_id,
                    item.start_window_id,
                    item.end_window_id,
                    item.severity,
                    f"{item.max_score:.10g}",
                    f"{item.mean_score:.10g}",
                    item.weak_label,
                    f"{item.confidence:.4f}",
                    item.source,
                ]
            )

    dataset_id = ""
    dataset_summary_path = dataset_dir / "dataset-summary.json"
    if dataset_summary_path.exists():
        dataset_summary = load_json(dataset_summary_path)
        dataset_id = str(dataset_summary.get("dataset_id", ""))

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "dataset_dir": str(dataset_dir),
        "dataset_id": dataset_id,
        "scoring_dir": str(scoring_dir),
        "output_dir": str(output_dir),
        "normal_score_quantile": args.normal_score_quantile,
        "normal_score_cutoff": normal_cutoff,
        "window_count": len(weak_window_rows),
        "event_count": len(event_labels),
        "weak_label_stats": {
            "positive": positive_count,
            "negative": negative_count,
            "unknown": unknown_count,
        },
        "feedback_event_count": len(feedback_by_event),
        "input_scoring_summary": {
            "event_count": scoring_summary.get("event_count", 0),
            "alert_window_count": scoring_summary.get("alert_window_count", 0),
            "threshold": scoring_summary.get("threshold", 0),
            "severity_count": scoring_summary.get("severity_count", {}),
        },
        "window_label_file": str(window_out),
        "event_label_file": str(events_out),
    }

    summary_path = output_dir / "weak-label-summary.json"
    with summary_path.open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
