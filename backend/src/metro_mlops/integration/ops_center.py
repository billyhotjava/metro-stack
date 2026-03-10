#!/usr/bin/env python3
"""Build ops-center integration payload and apply event actions."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ops center integration payload builder")
    parser.add_argument("--registry-file", required=True)
    parser.add_argument("--events-csv", required=True)
    parser.add_argument("--stream-summary", default="")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--state-file", default="")
    parser.add_argument("--status-filter", default="all", choices=["all", "open", "confirmed", "ticketed"])
    parser.add_argument("--severity-filter", default="all", choices=["all", "low", "medium", "high"])
    parser.add_argument("--confirm-event-id", type=int, default=0)
    parser.add_argument("--ticket-event-id", type=int, default=0)
    parser.add_argument("--ticket-system", default="dts-ticket")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def parse_time(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    state_file = Path(args.state_file) if args.state_file else output_dir / "ops-center-state.json"
    ticket_log = output_dir / "ticket-actions.jsonl"

    registry = load_json(Path(args.registry_file))
    models = registry.get("models", [])
    models_sorted = sorted(models, key=lambda x: x.get("updated_at", ""), reverse=True)
    prod = next((m for m in models_sorted if m.get("status") == "prod"), None)

    events: list[dict[str, Any]] = []
    with Path(args.events_csv).open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            events.append(
                {
                    "event_id": int(row["event_id"]),
                    "start_window_id": int(row["start_window_id"]),
                    "end_window_id": int(row["end_window_id"]),
                    "start_time": row["start_time"],
                    "end_time": row["end_time"],
                    "window_count": int(row["window_count"]),
                    "max_score": float(row["max_score"]),
                    "mean_score": float(row["mean_score"]),
                    "severity": row["severity"],
                    "cluster_id": row.get("cluster_id", "unknown"),
                    "top_features": row.get("top_features", ""),
                    "threshold_version": row.get("threshold_version", ""),
                }
            )

    state = {"events": {}, "tickets": []}
    if state_file.exists():
        state = load_json(state_file)
        state.setdefault("events", {})
        state.setdefault("tickets", [])

    for e in events:
        eid = str(e["event_id"])
        if eid not in state["events"]:
            state["events"][eid] = {"status": "open", "confirmed_at": "", "ticket_id": "", "ticketed_at": ""}

    if args.confirm_event_id > 0:
        k = str(args.confirm_event_id)
        if k in state["events"]:
            state["events"][k]["status"] = "confirmed"
            state["events"][k]["confirmed_at"] = now_utc()

    if args.ticket_event_id > 0:
        k = str(args.ticket_event_id)
        if k in state["events"]:
            ticket_id = f"{args.ticket_system}-{args.ticket_event_id}-{datetime.now(timezone.utc).strftime('%H%M%S')}"
            state["events"][k]["status"] = "ticketed"
            state["events"][k]["ticket_id"] = ticket_id
            state["events"][k]["ticketed_at"] = now_utc()
            ticket_item = {
                "timestamp": now_utc(),
                "event_id": args.ticket_event_id,
                "ticket_id": ticket_id,
                "ticket_system": args.ticket_system,
            }
            state["tickets"].append(ticket_item)
            with ticket_log.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(ticket_item, ensure_ascii=False))
                fp.write("\n")

    for e in events:
        s = state["events"][str(e["event_id"])]
        e["status"] = s["status"]
        e["confirmed_at"] = s["confirmed_at"]
        e["ticket_id"] = s["ticket_id"]
        e["ticketed_at"] = s["ticketed_at"]

    filtered = []
    for e in events:
        if args.status_filter != "all" and e["status"] != args.status_filter:
            continue
        if args.severity_filter != "all" and e["severity"] != args.severity_filter:
            continue
        filtered.append(e)

    trend_by_hour: dict[str, int] = {}
    for e in events:
        h = parse_time(e["start_time"]).strftime("%Y-%m-%d %H:00")
        trend_by_hour[h] = trend_by_hour.get(h, 0) + 1

    severity_counts: dict[str, int] = {"low": 0, "medium": 0, "high": 0}
    status_counts: dict[str, int] = {"open": 0, "confirmed": 0, "ticketed": 0}
    for e in events:
        severity_counts[e["severity"]] = severity_counts.get(e["severity"], 0) + 1
        status_counts[e["status"]] = status_counts.get(e["status"], 0) + 1

    stream_health: dict[str, Any] = {}
    if args.stream_summary and Path(args.stream_summary).exists():
        stream_health = load_json(Path(args.stream_summary))

    payload = {
        "timestamp": now_utc(),
        "model_monitor": {
            "prod_model_version": prod.get("version", "") if prod else "",
            "prod_model_artifact": prod.get("artifact_dir", "") if prod else "",
            "available_versions": [m.get("version", "") for m in models_sorted],
            "rollback_api": "/api/mlops/metro/models/rollback",
        },
        "scoring_health": {
            "window_count": stream_health.get("window_count"),
            "alert_window_count": stream_health.get("alert_window_count"),
            "event_count": stream_health.get("event_count"),
            "latency_p95_ms": stream_health.get("latency_p95_ms"),
            "sla_p95_pass": stream_health.get("sla_p95_pass"),
        },
        "anomaly_overview": {
            "severity_counts": severity_counts,
            "status_counts": status_counts,
            "trend_by_hour": trend_by_hour,
        },
        "filters": {"status_filter": args.status_filter, "severity_filter": args.severity_filter},
        "events": filtered,
        "actions": {
            "confirm_api": "/api/mlops/metro/events/{eventId}/confirm",
            "create_ticket_api": "/api/mlops/metro/events/{eventId}/ticket",
            "trace_api": "/api/mlops/metro/events/{eventId}/trace",
            "rollback_api": "/api/mlops/metro/models/rollback",
        },
    }

    api_contract = {
        "openapi": "3.0.0",
        "info": {"title": "Metro Ops Center API", "version": "v1"},
        "paths": {
            "/api/mlops/metro/dashboard": {"get": {"summary": "Get ops dashboard payload"}},
            "/api/mlops/metro/events/{eventId}/confirm": {"post": {"summary": "Confirm an anomaly event"}},
            "/api/mlops/metro/events/{eventId}/ticket": {"post": {"summary": "Create ticket for event"}},
            "/api/mlops/metro/models/rollback": {"post": {"summary": "Rollback model to target version"}},
        },
    }

    with state_file.open("w", encoding="utf-8") as fp:
        json.dump(state, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    with (output_dir / "ops-center-dashboard.json").open("w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    with (output_dir / "ops-center-api-contract.json").open("w", encoding="utf-8") as fp:
        json.dump(api_contract, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    summary = {
        "timestamp": now_utc(),
        "registry_file": str(args.registry_file),
        "events_csv": str(args.events_csv),
        "stream_summary": str(args.stream_summary),
        "state_file": str(state_file),
        "event_total": len(events),
        "event_filtered": len(filtered),
        "status_counts": status_counts,
        "severity_counts": severity_counts,
        "prod_model_version": prod.get("version", "") if prod else "",
    }
    with (output_dir / "ops-center-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

