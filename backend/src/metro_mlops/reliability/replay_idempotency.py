#!/usr/bin/env python3
"""Replay and idempotency baseline for metro alert events."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Replay and idempotency baseline")
    parser.add_argument("--events-jsonl", required=True, help="Input event stream jsonl")
    parser.add_argument("--scores-jsonl", default="", help="Optional score stream jsonl for SLA metrics")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--duplicate-factor", type=int, default=2, help="Duplicate write attempts per event")
    parser.add_argument("--replay-start", default="", help="Replay filter start_time >= value")
    parser.add_argument("--replay-end", default="", help="Replay filter end_time <= value")
    parser.add_argument("--sla-latency-target-ms", type=float, default=60000.0)
    parser.add_argument("--sla-replay-target-ms", type=float, default=60000.0)
    return parser.parse_args()


def parse_time(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            out.append(json.loads(line))
    return out


def idempotency_key(event: dict[str, Any]) -> str:
    base = "|".join(
        [
            str(event.get("model_version", "")),
            str(event.get("threshold_version", "")),
            str(event.get("start_window_id", "")),
            str(event.get("end_window_id", "")),
            str(event.get("start_time", "")),
            str(event.get("end_time", "")),
        ]
    )
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    events = load_jsonl(Path(args.events_jsonl))
    if not events:
        raise SystemExit("events-jsonl is empty")

    replay_filtered = []
    start_dt = parse_time(args.replay_start) if args.replay_start else None
    end_dt = parse_time(args.replay_end) if args.replay_end else None
    for event in events:
        s_time = parse_time(str(event["start_time"]))
        e_time = parse_time(str(event["end_time"]))
        if start_dt and s_time < start_dt:
            continue
        if end_dt and e_time > end_dt:
            continue
        replay_filtered.append(event)

    sink: dict[str, dict[str, Any]] = {}
    write_logs: list[dict[str, Any]] = []
    attempt_id = 0

    # Initial write with simulated retries/duplicates.
    for event in events:
        key = idempotency_key(event)
        for i in range(args.duplicate_factor):
            attempt_id += 1
            accepted = key not in sink
            if accepted:
                sink[key] = dict(event)
            write_logs.append(
                {
                    "ts": now_utc(),
                    "phase": "initial",
                    "attempt_id": attempt_id,
                    "duplicate_round": i + 1,
                    "idempotency_key": key,
                    "accepted": accepted,
                    "event_id": event.get("event_id"),
                    "start_time": event.get("start_time"),
                    "end_time": event.get("end_time"),
                }
            )

    unique_after_initial = len(sink)

    replay_start_perf = time.perf_counter()
    replay_inserted = 0
    replay_suppressed = 0
    for event in replay_filtered:
        attempt_id += 1
        key = idempotency_key(event)
        accepted = key not in sink
        if accepted:
            sink[key] = dict(event)
            replay_inserted += 1
        else:
            replay_suppressed += 1
        write_logs.append(
            {
                "ts": now_utc(),
                "phase": "replay",
                "attempt_id": attempt_id,
                "idempotency_key": key,
                "accepted": accepted,
                "event_id": event.get("event_id"),
                "start_time": event.get("start_time"),
                "end_time": event.get("end_time"),
            }
        )
    replay_duration_ms = (time.perf_counter() - replay_start_perf) * 1000.0

    # SLA metrics from score stream if available.
    score_latency_ms: list[float] = []
    if args.scores_jsonl:
        scores = load_jsonl(Path(args.scores_jsonl))
        for row in scores:
            if "latency_ms" in row:
                score_latency_ms.append(float(row["latency_ms"]))

    unique_events = list(sink.values())
    unique_events.sort(key=lambda x: (str(x.get("start_time", "")), int(x.get("event_id", 0))))

    with (output_dir / "sink-events.jsonl").open("w", encoding="utf-8") as fp:
        for row in unique_events:
            row = dict(row)
            row["idempotency_key"] = idempotency_key(row)
            fp.write(json.dumps(row, ensure_ascii=False))
            fp.write("\n")

    with (output_dir / "replay-events.jsonl").open("w", encoding="utf-8") as fp:
        for row in replay_filtered:
            fp.write(json.dumps(row, ensure_ascii=False))
            fp.write("\n")

    with (output_dir / "sink-upsert-log.jsonl").open("w", encoding="utf-8") as fp:
        for row in write_logs:
            fp.write(json.dumps(row, ensure_ascii=False))
            fp.write("\n")

    score_p95 = float(np.quantile(np.array(score_latency_ms, dtype=np.float64), 0.95)) if score_latency_ms else None
    sla = {
        "timestamp": now_utc(),
        "score_latency_p95_ms": score_p95,
        "score_latency_target_ms": args.sla_latency_target_ms,
        "score_latency_pass": bool(score_p95 is None or score_p95 <= args.sla_latency_target_ms),
        "replay_duration_ms": replay_duration_ms,
        "replay_target_ms": args.sla_replay_target_ms,
        "replay_pass": bool(replay_duration_ms <= args.sla_replay_target_ms),
    }
    with (output_dir / "sla-metrics.json").open("w", encoding="utf-8") as fp:
        json.dump(sla, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    summary = {
        "timestamp": now_utc(),
        "events_input_count": len(events),
        "duplicate_factor": args.duplicate_factor,
        "initial_attempt_count": len(events) * args.duplicate_factor,
        "unique_after_initial": unique_after_initial,
        "initial_suppressed_duplicates": len(events) * args.duplicate_factor - unique_after_initial,
        "replay_input_count": len(replay_filtered),
        "replay_inserted": replay_inserted,
        "replay_suppressed_duplicates": replay_suppressed,
        "unique_after_replay": len(sink),
        "idempotency_effective": bool(replay_inserted == 0 and len(sink) == unique_after_initial),
        "paths": {
            "sink_events_jsonl": str(output_dir / "sink-events.jsonl"),
            "replay_events_jsonl": str(output_dir / "replay-events.jsonl"),
            "upsert_log_jsonl": str(output_dir / "sink-upsert-log.jsonl"),
            "sla_metrics_json": str(output_dir / "sla-metrics.json"),
        },
    }
    with (output_dir / "replay-idempotency-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    runbook = f"""# Replay Runbook (P2-02)

1. 输入事件流: `{args.events_jsonl}`
2. 可选输入分数流: `{args.scores_jsonl or '(none)'}`
3. 幂等键规则: sha1(model_version|threshold_version|start_window_id|end_window_id|start_time|end_time)
4. Replay 范围:
   - replay-start: `{args.replay_start or '(full)'}`
   - replay-end: `{args.replay_end or '(full)'}`
5. 验证项:
   - `idempotency_effective == true`
   - `replay_inserted == 0`
   - `score_latency_pass == true`
   - `replay_pass == true`
"""
    (output_dir / "replay-runbook.md").write_text(runbook, encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(sla, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

