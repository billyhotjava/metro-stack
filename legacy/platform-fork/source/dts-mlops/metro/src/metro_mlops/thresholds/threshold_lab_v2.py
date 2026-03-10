#!/usr/bin/env python3
"""Threshold lab v2 with static/EWMA/POT strategies and hysteresis aggregation."""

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
class WindowScore:
    ordinal: int
    window_id: int
    start_idx: int
    end_idx: int
    start_time: str
    end_time: str
    score: float


@dataclass
class Event:
    event_id: int
    start_window_id: int
    end_window_id: int
    start_time: str
    end_time: str
    window_count: int
    max_score: float
    mean_score: float
    severity: str


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Threshold lab v2 (static, ewma, pot)")
    parser.add_argument("--scoring-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--weak-label-window-file", default="")
    parser.add_argument("--static-quantile", type=float, default=0.995)
    parser.add_argument("--ewma-alpha", type=float, default=0.15)
    parser.add_argument("--ewma-z", type=float, default=3.0)
    parser.add_argument("--pot-tail-quantile", type=float, default=0.98)
    parser.add_argument("--pot-risk", type=float, default=0.01)
    parser.add_argument("--hysteresis-low-ratio", type=float, default=0.85)
    parser.add_argument("--min-event-windows", type=int, default=2)
    parser.add_argument("--max-gap-windows", type=int, default=1)
    parser.add_argument("--target-alert-ratio", type=float, default=0.02)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_window_scores(path: Path) -> list[WindowScore]:
    out: list[WindowScore] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for i, row in enumerate(reader):
            out.append(
                WindowScore(
                    ordinal=i,
                    window_id=int(row["window_id"]),
                    start_idx=int(row["start_idx"]),
                    end_idx=int(row["end_idx"]),
                    start_time=row["start_time"],
                    end_time=row["end_time"],
                    score=float(row["score"]),
                )
            )
    if not out:
        raise ValueError(f"No window score rows in {path}")
    return out


def load_weak_labels(path: Path) -> dict[int, int]:
    labels: dict[int, int] = {}
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            label = int(row["weak_label"])
            if label == -1:
                continue
            labels[int(row["window_id"])] = label
    return labels


def severity(score: float, threshold: float) -> str:
    ratio = score / max(threshold, 1e-12)
    if ratio >= 2.0:
        return "high"
    if ratio >= 1.5:
        return "medium"
    return "low"


def apply_hysteresis(scores: np.ndarray, thresholds: np.ndarray, low_ratio: float) -> np.ndarray:
    active = False
    flags = np.zeros(scores.shape[0], dtype=bool)
    for i, (score, th) in enumerate(zip(scores, thresholds, strict=True)):
        if not active:
            if score >= th:
                active = True
                flags[i] = True
        else:
            low_th = th * low_ratio
            if score < low_th:
                active = False
            else:
                flags[i] = True
    return flags


def aggregate_events(
    windows: list[WindowScore],
    flags: np.ndarray,
    scores: np.ndarray,
    thresholds: np.ndarray,
    min_event_windows: int,
    max_gap_windows: int,
) -> list[Event]:
    idx = np.where(flags)[0].tolist()
    if not idx:
        return []

    segments: list[list[int]] = [[idx[0]]]
    for cur in idx[1:]:
        prev = segments[-1][-1]
        if cur - prev <= max_gap_windows + 1:
            segments[-1].append(cur)
        else:
            segments.append([cur])

    events: list[Event] = []
    for seg in segments:
        if len(seg) < min_event_windows:
            continue
        first = windows[seg[0]]
        last = windows[seg[-1]]
        seg_scores = scores[seg]
        seg_th = thresholds[seg]
        max_score = float(np.max(seg_scores))
        mean_score = float(np.mean(seg_scores))
        max_ratio_idx = int(np.argmax(seg_scores / np.maximum(seg_th, 1e-12)))
        sev = severity(float(seg_scores[max_ratio_idx]), float(seg_th[max_ratio_idx]))
        events.append(
            Event(
                event_id=len(events) + 1,
                start_window_id=first.window_id,
                end_window_id=last.window_id,
                start_time=first.start_time,
                end_time=last.end_time,
                window_count=len(seg),
                max_score=max_score,
                mean_score=mean_score,
                severity=sev,
            )
        )
    return events


def weak_metrics(flags: np.ndarray, windows: list[WindowScore], labels: dict[int, int]) -> dict[str, Any]:
    if not labels:
        return {"labeled_window_count": 0, "precision": None, "recall": None, "f1": None}

    tp = fp = fn = 0
    labeled = 0
    for i, w in enumerate(windows):
        if w.window_id not in labels:
            continue
        labeled += 1
        true = labels[w.window_id]
        pred = 1 if flags[i] else 0
        if pred == 1 and true == 1:
            tp += 1
        elif pred == 1 and true == 0:
            fp += 1
        elif pred == 0 and true == 1:
            fn += 1

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return {
        "labeled_window_count": labeled,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }


def pot_threshold(scores: np.ndarray, tail_q: float, risk: float) -> float:
    u = float(np.quantile(scores, tail_q))
    excess = scores[scores > u] - u
    if excess.size < 10:
        return float(np.quantile(scores, 0.995))

    m = float(np.mean(excess))
    v = float(np.var(excess))
    if m <= 1e-12:
        return float(np.quantile(scores, 0.995))

    if v <= m * m * 1.0001:
        xi = 0.0
        beta = m
    else:
        xi = 0.5 * (1.0 - (m * m) / max(v, 1e-12))
        xi = float(max(min(xi, 0.9), -0.9))
        beta = 0.5 * m * (1.0 + (m * m) / max(v, 1e-12))

    n = float(scores.size)
    nu = float(excess.size)
    risk = float(max(min(risk, 0.2), 1e-6))

    if xi == 0.0:
        th = u + beta * np.log(max(nu / (n * risk), 1.0))
    else:
        ratio = (n * risk) / nu
        th = u + (beta / xi) * (ratio ** (-xi) - 1.0)

    return float(max(th, u))


def strategy_static(scores: np.ndarray, q: float) -> np.ndarray:
    th = float(np.quantile(scores, q))
    return np.full(scores.shape[0], th, dtype=np.float64)


def strategy_ewma(scores: np.ndarray, alpha: float, z: float) -> np.ndarray:
    alpha = float(max(min(alpha, 1.0), 1e-6))
    m = float(scores[0])
    s2 = 0.0
    out = []
    for x in scores:
        m = alpha * float(x) + (1.0 - alpha) * m
        s2 = alpha * ((float(x) - m) ** 2) + (1.0 - alpha) * s2
        th = m + z * float(np.sqrt(max(s2, 1e-12)))
        out.append(th)
    return np.array(out, dtype=np.float64)


def evaluate_strategy(
    strategy_id: str,
    windows: list[WindowScore],
    scores: np.ndarray,
    thresholds: np.ndarray,
    labels: dict[int, int],
    args: argparse.Namespace,
) -> dict[str, Any]:
    raw_flags = scores >= thresholds
    hysteresis_flags = apply_hysteresis(scores, thresholds, args.hysteresis_low_ratio)
    events = aggregate_events(
        windows=windows,
        flags=hysteresis_flags,
        scores=scores,
        thresholds=thresholds,
        min_event_windows=args.min_event_windows,
        max_gap_windows=args.max_gap_windows,
    )
    weak = weak_metrics(hysteresis_flags, windows, labels)

    alert_window_count = int(np.sum(hysteresis_flags))
    alert_ratio = alert_window_count / max(len(windows), 1)

    if weak.get("f1") is not None:
        objective = float(weak["f1"]) - abs(alert_ratio - args.target_alert_ratio) * 0.1
    else:
        objective = -abs(alert_ratio - args.target_alert_ratio)

    return {
        "strategy_id": strategy_id,
        "threshold_mean": float(np.mean(thresholds)),
        "raw_alert_window_count": int(np.sum(raw_flags)),
        "alert_window_count": alert_window_count,
        "alert_ratio": alert_ratio,
        "event_count": len(events),
        "objective": objective,
        "weak_metrics": weak,
        "events": events,
        "thresholds": thresholds,
        "flags": hysteresis_flags,
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def write_events_csv(path: Path, events: list[Event]) -> None:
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
        for e in events:
            writer.writerow(
                [
                    e.event_id,
                    e.start_window_id,
                    e.end_window_id,
                    e.start_time,
                    e.end_time,
                    e.window_count,
                    f"{e.max_score:.10g}",
                    f"{e.mean_score:.10g}",
                    e.severity,
                ]
            )


def main() -> int:
    args = parse_args()
    scoring_dir = Path(args.scoring_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    window_scores = load_window_scores(scoring_dir / "window-scores.csv")
    scoring_summary = load_json(scoring_dir / "scoring-summary.json")
    scores = np.array([x.score for x in window_scores], dtype=np.float64)

    weak_labels: dict[int, int] = {}
    weak_label_source = ""
    if args.weak_label_window_file:
        weak_label_source = args.weak_label_window_file
        weak_labels = load_weak_labels(Path(args.weak_label_window_file))

    static_th = strategy_static(scores, args.static_quantile)
    ewma_th = strategy_ewma(scores, args.ewma_alpha, args.ewma_z)
    pot_th_value = pot_threshold(scores, args.pot_tail_quantile, args.pot_risk)
    pot_th = np.full(scores.shape[0], pot_th_value, dtype=np.float64)

    runs = [
        evaluate_strategy("static", window_scores, scores, static_th, weak_labels, args),
        evaluate_strategy("ewma", window_scores, scores, ewma_th, weak_labels, args),
        evaluate_strategy("pot", window_scores, scores, pot_th, weak_labels, args),
    ]

    runs.sort(key=lambda x: x["objective"], reverse=True)
    best = runs[0]

    comparison_rows = []
    for item in runs:
        weak = item["weak_metrics"]
        comparison_rows.append(
            {
                "strategy_id": item["strategy_id"],
                "threshold_mean": round(item["threshold_mean"], 10),
                "raw_alert_window_count": item["raw_alert_window_count"],
                "alert_window_count": item["alert_window_count"],
                "alert_ratio": round(item["alert_ratio"], 6),
                "event_count": item["event_count"],
                "objective": round(item["objective"], 6),
                "weak_f1": weak.get("f1"),
                "weak_precision": weak.get("precision"),
                "weak_recall": weak.get("recall"),
            }
        )

    with (output_dir / "strategy-comparison.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(comparison_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comparison_rows)

    write_json(
        output_dir / "strategy-comparison.json",
        {
            "timestamp": now_utc(),
            "rows": comparison_rows,
        },
    )

    write_events_csv(output_dir / "selected-alert-events.csv", best["events"])
    with (output_dir / "selected-alert-events.jsonl").open("w", encoding="utf-8") as fp:
        for e in best["events"]:
            fp.write(json.dumps(e.__dict__, ensure_ascii=False) + "\n")

    selected = {
        "timestamp": now_utc(),
        "strategy_id": best["strategy_id"],
        "threshold_mean": best["threshold_mean"],
        "alert_window_count": best["alert_window_count"],
        "event_count": best["event_count"],
        "objective": best["objective"],
        "weak_metrics": best["weak_metrics"],
        "params": {
            "static_quantile": args.static_quantile,
            "ewma_alpha": args.ewma_alpha,
            "ewma_z": args.ewma_z,
            "pot_tail_quantile": args.pot_tail_quantile,
            "pot_risk": args.pot_risk,
            "hysteresis_low_ratio": args.hysteresis_low_ratio,
            "min_event_windows": args.min_event_windows,
            "max_gap_windows": args.max_gap_windows,
        },
    }
    write_json(output_dir / "selected-strategy.json", selected)

    summary = {
        "timestamp": now_utc(),
        "scoring_dir": str(scoring_dir),
        "dataset_id": scoring_summary.get("dataset_id", ""),
        "model_run_id": scoring_summary.get("model_run_id", ""),
        "strategy_count": len(runs),
        "selected_strategy": selected["strategy_id"],
        "selected_objective": selected["objective"],
        "weak_label_source": weak_label_source,
        "output_dir": str(output_dir),
    }
    write_json(output_dir / "threshold-lab-summary.json", summary)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
