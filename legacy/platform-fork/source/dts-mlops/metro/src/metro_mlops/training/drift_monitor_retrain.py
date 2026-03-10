#!/usr/bin/env python3
"""Monitor score drift and trigger retrain when drift gates are violated."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Drift monitor and auto retrain")
    parser.add_argument("--baseline-window-scores", required=True)
    parser.add_argument("--current-stream-scores", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--ks-threshold", type=float, default=0.12)
    parser.add_argument("--psi-threshold", type=float, default=0.2)
    parser.add_argument("--alert-rate-delta-threshold", type=float, default=0.03)
    parser.add_argument("--force-trigger", action="store_true")
    parser.add_argument("--retrain-epochs", type=int, default=1)
    parser.add_argument("--python-bin", default=sys.executable)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    return parser.parse_args()


def read_baseline_scores(path: Path) -> tuple[np.ndarray, float]:
    scores = []
    alerts = 0
    total = 0
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            score = float(row["score"])
            scores.append(score)
            alerts += int(row.get("is_alert", "0"))
            total += 1
    arr = np.array(scores, dtype=np.float64)
    alert_ratio = alerts / max(total, 1)
    return arr, float(alert_ratio)


def read_stream_scores(path: Path) -> tuple[np.ndarray, float]:
    scores = []
    alerts = 0
    total = 0
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            scores.append(float(row["score"]))
            alerts += 1 if bool(row.get("is_alert", False)) else 0
            total += 1
    arr = np.array(scores, dtype=np.float64)
    alert_ratio = alerts / max(total, 1)
    return arr, float(alert_ratio)


def ks_statistic(a: np.ndarray, b: np.ndarray) -> float:
    a_sorted = np.sort(a)
    b_sorted = np.sort(b)
    grid = np.sort(np.unique(np.concatenate([a_sorted, b_sorted])))
    cdf_a = np.searchsorted(a_sorted, grid, side="right") / max(len(a_sorted), 1)
    cdf_b = np.searchsorted(b_sorted, grid, side="right") / max(len(b_sorted), 1)
    return float(np.max(np.abs(cdf_a - cdf_b)))


def psi_score(a: np.ndarray, b: np.ndarray, bins: int = 10) -> float:
    if len(a) == 0 or len(b) == 0:
        return 0.0
    quantiles = np.linspace(0, 1, bins + 1)
    edges = np.quantile(a, quantiles)
    edges[0] = min(edges[0], np.min(b)) - 1e-9
    edges[-1] = max(edges[-1], np.max(b)) + 1e-9

    a_counts, _ = np.histogram(a, bins=edges)
    b_counts, _ = np.histogram(b, bins=edges)
    a_ratio = a_counts / max(np.sum(a_counts), 1)
    b_ratio = b_counts / max(np.sum(b_counts), 1)

    eps = 1e-8
    psi = np.sum((b_ratio - a_ratio) * np.log((b_ratio + eps) / (a_ratio + eps)))
    return float(psi)


def trigger_retrain(args: argparse.Namespace, retrain_dir: Path) -> tuple[int, str]:
    cmd = [
        args.python_bin,
        "-m",
        "metro_mlops.training.train_lstm_ae",
        "--dataset-dir",
        args.dataset_dir,
        "--output-dir",
        str(retrain_dir),
        "--epochs",
        str(args.retrain_epochs),
        "--batch-size",
        "64",
        "--hidden-size",
        "64",
        "--latent-size",
        "16",
        "--num-layers",
        "1",
        "--lr",
        "0.001",
        "--weight-decay",
        "1e-5",
        "--patience",
        "2",
        "--threshold-quantile",
        "0.995",
        "--seed",
        "20260220",
        "--device",
        args.device,
    ]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    log_text = proc.stdout + "\n" + proc.stderr
    return proc.returncode, log_text


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    baseline_scores, baseline_alert_ratio = read_baseline_scores(Path(args.baseline_window_scores))
    current_scores, current_alert_ratio = read_stream_scores(Path(args.current_stream_scores))

    ks = ks_statistic(baseline_scores, current_scores)
    psi = psi_score(baseline_scores, current_scores, bins=10)
    alert_rate_delta = abs(current_alert_ratio - baseline_alert_ratio)

    trigger = (
        ks >= args.ks_threshold
        or psi >= args.psi_threshold
        or alert_rate_delta >= args.alert_rate_delta_threshold
        or args.force_trigger
    )

    retrain_dir = output_dir / "retrain"
    retrain_status: dict[str, Any] = {
        "triggered": bool(trigger),
        "return_code": None,
        "metrics_file": "",
    }

    if trigger:
        retrain_dir.mkdir(parents=True, exist_ok=True)
        return_code, log_text = trigger_retrain(args, retrain_dir)
        (output_dir / "retrain.log").write_text(log_text, encoding="utf-8")
        retrain_status["return_code"] = return_code
        retrain_status["metrics_file"] = str(retrain_dir / "training-metrics.json")
        retrain_status["ok"] = bool(return_code == 0)
        if return_code != 0:
            retrain_status["error"] = "retrain command failed"

    summary = {
        "timestamp": now_utc(),
        "baseline_window_scores": args.baseline_window_scores,
        "current_stream_scores": args.current_stream_scores,
        "dataset_dir": args.dataset_dir,
        "drift_metrics": {
            "ks": ks,
            "psi": psi,
            "baseline_alert_ratio": baseline_alert_ratio,
            "current_alert_ratio": current_alert_ratio,
            "alert_rate_delta": alert_rate_delta,
        },
        "thresholds": {
            "ks_threshold": args.ks_threshold,
            "psi_threshold": args.psi_threshold,
            "alert_rate_delta_threshold": args.alert_rate_delta_threshold,
        },
        "trigger": {
            "force_trigger": bool(args.force_trigger),
            "retrain_triggered": bool(trigger),
        },
        "retrain": retrain_status,
        "output_dir": str(output_dir),
    }

    with (output_dir / "drift-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
