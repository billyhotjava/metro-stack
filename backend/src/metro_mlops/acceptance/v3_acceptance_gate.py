#!/usr/bin/env python3
"""Aggregate v3.0.1 evidence and generate acceptance gate decision."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class GateItem:
    gate_id: str
    level: str
    status: str
    title: str
    evidence: str
    detail: str


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Metro v3.0.1 acceptance gate")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--contract-summary", required=True)
    parser.add_argument("--dataset-summary", required=True)
    parser.add_argument("--training-metrics", required=True)
    parser.add_argument("--scoring-summary", required=True)
    parser.add_argument("--stream-summary", required=True)
    parser.add_argument("--drift-summary", required=True)
    parser.add_argument("--registry-summary", required=True)
    parser.add_argument("--root-cause-summary", required=True)
    parser.add_argument("--feedback-loop-summary", required=True)
    parser.add_argument("--rollout-summary", required=True)
    parser.add_argument("--threshold-lab-summary", default="")
    parser.add_argument("--denoise-summary", default="")
    parser.add_argument("--tuning-summary", default="")
    parser.add_argument("--release-gate-checklist", default="")
    parser.add_argument("--line-rollout-validation", default="")
    parser.add_argument("--budget-summary", default="")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def safe_load(path: str) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    return load_json(p)


def add_item(
    items: list[GateItem],
    gate_id: str,
    level: str,
    ok: bool,
    title: str,
    evidence: str,
    detail: str,
) -> None:
    items.append(
        GateItem(
            gate_id=gate_id,
            level=level,
            status="pass" if ok else "fail",
            title=title,
            evidence=evidence,
            detail=detail,
        )
    )


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def main() -> int:
    args = parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    contract = load_json(Path(args.contract_summary))
    dataset = load_json(Path(args.dataset_summary))
    training = load_json(Path(args.training_metrics))
    scoring = load_json(Path(args.scoring_summary))
    stream = load_json(Path(args.stream_summary))
    drift = load_json(Path(args.drift_summary))
    registry = load_json(Path(args.registry_summary))
    root_cause = load_json(Path(args.root_cause_summary))
    feedback = load_json(Path(args.feedback_loop_summary))
    rollout = load_json(Path(args.rollout_summary))

    threshold_lab = safe_load(args.threshold_lab_summary)
    denoise = safe_load(args.denoise_summary)
    tuning = safe_load(args.tuning_summary)
    release_gate = safe_load(args.release_gate_checklist)
    line_validation = safe_load(args.line_rollout_validation)
    budget = safe_load(args.budget_summary)

    checks: list[GateItem] = []

    add_item(
        checks,
        "H-01",
        "hard",
        bool(contract.get("ok", False)) and safe_int(contract.get("error_count", 1), 1) == 0,
        "Data contract passes with zero blocking errors",
        args.contract_summary,
        f"ok={contract.get('ok')} error_count={contract.get('error_count')}",
    )

    window_count = safe_int(dataset.get("window_count"))
    feature_count = safe_int(dataset.get("selected_feature_count") or dataset.get("feature_count"))
    add_item(
        checks,
        "H-02",
        "hard",
        window_count >= 1000 and feature_count >= 50,
        "Dataset scale is sufficient for baseline training",
        args.dataset_summary,
        f"window_count={window_count} feature_count={feature_count}",
    )

    threshold = safe_float(training.get("threshold"))
    valid_windows = safe_int(training.get("valid_windows"))
    best_valid_loss = safe_float(training.get("best_valid_loss"), default=-1.0)
    add_item(
        checks,
        "H-03",
        "hard",
        threshold > 0 and valid_windows > 0 and best_valid_loss > 0,
        "Training artifacts are valid",
        args.training_metrics,
        f"threshold={threshold:.6f} valid_windows={valid_windows} best_valid_loss={best_valid_loss:.6f}",
    )

    scoring_windows = safe_int(scoring.get("window_count"))
    scoring_alert_windows = safe_int(scoring.get("alert_window_count"))
    scoring_events = safe_int(scoring.get("event_count"))
    alert_ratio = (scoring_alert_windows / scoring_windows) if scoring_windows > 0 else 0.0
    add_item(
        checks,
        "H-04",
        "hard",
        scoring_windows > 0 and scoring_events >= 1 and 0.0 < alert_ratio <= 0.2,
        "Offline scoring produces controllable alert/event ratio",
        args.scoring_summary,
        f"window_count={scoring_windows} alert_ratio={alert_ratio:.4f} event_count={scoring_events}",
    )

    stream_sla = bool(stream.get("sla_p95_pass", False))
    threshold_updates = safe_int(stream.get("threshold_update_count"))
    add_item(
        checks,
        "H-05",
        "hard",
        stream_sla and threshold_updates >= 1,
        "Streaming SLA and threshold hotload are both verified",
        args.stream_summary,
        f"sla_p95_pass={stream_sla} threshold_update_count={threshold_updates}",
    )

    retrain_ok = bool(((drift.get("retrain") or {}).get("ok", False)))
    add_item(
        checks,
        "H-06",
        "hard",
        retrain_ok,
        "Drift-trigger retrain is executable",
        args.drift_summary,
        f"retrain_ok={retrain_ok}",
    )

    canary_pass = bool(registry.get("canary_pass", False))
    prod_version = str(registry.get("prod_version", "")).strip()
    add_item(
        checks,
        "H-07",
        "hard",
        canary_pass and bool(prod_version),
        "Model governance canary gate and prod promotion pass",
        args.registry_summary,
        f"canary_pass={canary_pass} prod_version={prod_version}",
    )

    root_event_count = safe_int(root_cause.get("event_count"))
    add_item(
        checks,
        "H-08",
        "hard",
        root_event_count >= 1,
        "Root-cause explanation is generated for anomaly events",
        args.root_cause_summary,
        f"event_count={root_event_count}",
    )

    closed_loop = bool(feedback.get("closed_loop_effective", False))
    feedback_count = safe_int(feedback.get("feedback_event_count"))
    add_item(
        checks,
        "H-09",
        "hard",
        closed_loop and feedback_count >= 1,
        "Ticket feedback loop is effective",
        args.feedback_loop_summary,
        f"closed_loop_effective={closed_loop} feedback_event_count={feedback_count}",
    )

    line_count = safe_int(rollout.get("line_count"))
    total_instances = safe_int(rollout.get("total_required_instances"))
    annual_budget = safe_float(rollout.get("annual_budget_estimate"))
    add_item(
        checks,
        "H-10",
        "hard",
        line_count >= 2 and total_instances >= 1 and annual_budget > 0,
        "Multi-line rollout and capacity plan are available",
        args.rollout_summary,
        f"line_count={line_count} total_required_instances={total_instances} annual_budget={annual_budget:.2f}",
    )

    selected_strategy = str(threshold_lab.get("selected_strategy", "")).strip()
    add_item(
        checks,
        "S-01",
        "soft",
        bool(selected_strategy),
        "Threshold strategy tuning output exists",
        args.threshold_lab_summary,
        f"selected_strategy={selected_strategy}",
    )

    final_events = safe_int(denoise.get("final_event_count"))
    source_events = safe_int(denoise.get("source_event_count"))
    add_item(
        checks,
        "S-02",
        "soft",
        source_events >= 0 and final_events <= max(source_events, 1),
        "Alert denoise suppresses noise without event explosion",
        args.denoise_summary,
        f"source_event_count={source_events} final_event_count={final_events}",
    )

    success_count = safe_int(tuning.get("success_count"))
    trial_count = safe_int(tuning.get("trial_count"))
    add_item(
        checks,
        "S-03",
        "soft",
        success_count >= 1 and trial_count >= success_count,
        "Hyperparameter tuning has successful candidates",
        args.tuning_summary,
        f"trial_count={trial_count} success_count={success_count}",
    )

    release_gate_pass = bool(((release_gate.get("canary_gate") or {}).get("pass", False)))
    add_item(
        checks,
        "S-04",
        "soft",
        release_gate_pass if release_gate else True,
        "Release gate checklist is consistent",
        args.release_gate_checklist,
        f"canary_gate_pass={release_gate_pass}",
    )

    line_validated = bool(line_validation.get("validated", False))
    add_item(
        checks,
        "S-05",
        "soft",
        line_validated if line_validation else line_count >= 2,
        "Line rollout validation passes",
        args.line_rollout_validation,
        f"validated={line_validated}",
    )

    budget_value = safe_float(budget.get("annual_budget_estimate"), annual_budget)
    add_item(
        checks,
        "S-06",
        "soft",
        budget_value > 0,
        "Budget estimate is present",
        args.budget_summary,
        f"annual_budget_estimate={budget_value:.2f}",
    )

    hard_items = [x for x in checks if x.level == "hard"]
    soft_items = [x for x in checks if x.level == "soft"]
    hard_fail = [x for x in hard_items if x.status == "fail"]
    soft_fail = [x for x in soft_items if x.status == "fail"]

    release_recommendation = "go"
    if hard_fail:
        release_recommendation = "block"
    elif len(soft_fail) > 2:
        release_recommendation = "review"

    checklist = {
        "timestamp": now_utc(),
        "version": "v3.0.1",
        "items": [asdict(x) for x in checks],
    }
    summary = {
        "timestamp": checklist["timestamp"],
        "version": "v3.0.1",
        "hard_total": len(hard_items),
        "hard_pass": len(hard_items) - len(hard_fail),
        "hard_fail": len(hard_fail),
        "soft_total": len(soft_items),
        "soft_pass": len(soft_items) - len(soft_fail),
        "soft_fail": len(soft_fail),
        "release_recommendation": release_recommendation,
        "blocking_items": [x.gate_id for x in hard_fail],
        "soft_risk_items": [x.gate_id for x in soft_fail],
        "key_metrics": {
            "dataset_id": str(dataset.get("dataset_id", "")),
            "model_run_id": str(training.get("run_id", "")),
            "scoring_event_count": scoring_events,
            "stream_threshold_update_count": threshold_updates,
            "line_count": line_count,
            "annual_budget_estimate": annual_budget,
        },
    }

    (out_dir / "acceptance-gate-checklist.json").write_text(
        json.dumps(checklist, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "acceptance-gate-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        f"# Metro v3.0.1 Acceptance Gate ({summary['timestamp']})",
        "",
        f"- Release recommendation: `{release_recommendation}`",
        f"- Hard gates: `{summary['hard_pass']}/{summary['hard_total']}` pass",
        f"- Soft gates: `{summary['soft_pass']}/{summary['soft_total']}` pass",
        "",
        "## Blocking Items",
    ]
    if hard_fail:
        for item in hard_fail:
            lines.append(f"- `{item.gate_id}` {item.title}: {item.detail}")
    else:
        lines.append("- none")

    lines.extend(["", "## Soft Risk Items"])
    if soft_fail:
        for item in soft_fail:
            lines.append(f"- `{item.gate_id}` {item.title}: {item.detail}")
    else:
        lines.append("- none")

    (out_dir / "acceptance-gate-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

