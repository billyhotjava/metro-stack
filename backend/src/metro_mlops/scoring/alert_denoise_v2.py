#!/usr/bin/env python3
"""Denoise and aggregate alert events for operations consumption."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class EventRow:
    event_id: int
    start_window_id: int
    end_window_id: int
    start_time: str
    end_time: str
    window_count: int
    max_score: float
    mean_score: float
    severity: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Alert denoise and event aggregation v2")
    parser.add_argument("--events-csv", required=True, help="Input events csv from p0-04/p1-02")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--merge-gap-seconds", type=int, default=120)
    parser.add_argument("--max-events-per-hour", type=int, default=3)
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_ts(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S")


def to_ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def load_events(path: Path) -> list[EventRow]:
    out: list[EventRow] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            out.append(
                EventRow(
                    event_id=int(row["event_id"]),
                    start_window_id=int(row["start_window_id"]),
                    end_window_id=int(row["end_window_id"]),
                    start_time=row["start_time"],
                    end_time=row["end_time"],
                    window_count=int(row["window_count"]),
                    max_score=float(row["max_score"]),
                    mean_score=float(row["mean_score"]),
                    severity=row["severity"],
                )
            )
    out.sort(key=lambda x: x.start_time)
    return out


def merge_events(events: list[EventRow], merge_gap_seconds: int) -> list[EventRow]:
    if not events:
        return []

    merged: list[EventRow] = [events[0]]
    for event in events[1:]:
        prev = merged[-1]
        prev_end = parse_ts(prev.end_time)
        cur_start = parse_ts(event.start_time)
        gap = (cur_start - prev_end).total_seconds()
        if gap <= merge_gap_seconds:
            merged[-1] = EventRow(
                event_id=prev.event_id,
                start_window_id=min(prev.start_window_id, event.start_window_id),
                end_window_id=max(prev.end_window_id, event.end_window_id),
                start_time=prev.start_time if parse_ts(prev.start_time) <= parse_ts(event.start_time) else event.start_time,
                end_time=prev.end_time if parse_ts(prev.end_time) >= parse_ts(event.end_time) else event.end_time,
                window_count=prev.window_count + event.window_count,
                max_score=max(prev.max_score, event.max_score),
                mean_score=(prev.mean_score * prev.window_count + event.mean_score * event.window_count)
                / max(prev.window_count + event.window_count, 1),
                severity=prev.severity if prev.max_score >= event.max_score else event.severity,
            )
        else:
            merged.append(event)

    renumbered: list[EventRow] = []
    for i, event in enumerate(merged, start=1):
        renumbered.append(
            EventRow(
                event_id=i,
                start_window_id=event.start_window_id,
                end_window_id=event.end_window_id,
                start_time=event.start_time,
                end_time=event.end_time,
                window_count=event.window_count,
                max_score=event.max_score,
                mean_score=event.mean_score,
                severity=event.severity,
            )
        )
    return renumbered


def hour_bucket(ts: str) -> str:
    return parse_ts(ts).strftime("%Y-%m-%dT%H:00:00")


def apply_hourly_rate_limit(events: list[EventRow], max_events_per_hour: int) -> tuple[list[EventRow], int]:
    if max_events_per_hour <= 0:
        return events, 0

    grouped: dict[str, list[EventRow]] = {}
    for event in events:
        grouped.setdefault(hour_bucket(event.start_time), []).append(event)

    kept: list[EventRow] = []
    suppressed = 0
    for _, rows in grouped.items():
        rows_sorted = sorted(rows, key=lambda x: (x.max_score, x.window_count), reverse=True)
        kept.extend(rows_sorted[:max_events_per_hour])
        suppressed += max(len(rows_sorted) - max_events_per_hour, 0)

    kept.sort(key=lambda x: x.start_time)
    for i, row in enumerate(kept, start=1):
        row.event_id = i
    return kept, suppressed


def write_events_csv(path: Path, events: list[EventRow]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "event_id",
                "start_window_id",
                "end_window_id",
                "start_time",
                "end_time",
                "window_count",
                "max_score",
                "mean_score",
                "severity",
            ]
        )
        for event in events:
            writer.writerow(
                [
                    event.event_id,
                    event.start_window_id,
                    event.end_window_id,
                    event.start_time,
                    event.end_time,
                    event.window_count,
                    f"{event.max_score:.10g}",
                    f"{event.mean_score:.10g}",
                    event.severity,
                ]
            )


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_events = load_events(Path(args.events_csv))
    merged = merge_events(source_events, args.merge_gap_seconds)
    final_events, suppressed = apply_hourly_rate_limit(merged, args.max_events_per_hour)

    write_events_csv(output_dir / "denoised-events.csv", final_events)
    with (output_dir / "denoised-events.jsonl").open("w", encoding="utf-8") as fp:
        for row in final_events:
            fp.write(json.dumps(row.__dict__, ensure_ascii=False) + "\n")

    summary: dict[str, Any] = {
        "timestamp": now_utc(),
        "events_csv": args.events_csv,
        "output_dir": str(output_dir),
        "merge_gap_seconds": args.merge_gap_seconds,
        "max_events_per_hour": args.max_events_per_hour,
        "source_event_count": len(source_events),
        "merged_event_count": len(merged),
        "final_event_count": len(final_events),
        "suppressed_by_rate_limit": suppressed,
    }

    with (output_dir / "denoise-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
