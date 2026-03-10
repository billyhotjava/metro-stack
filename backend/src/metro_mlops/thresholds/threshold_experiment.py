#!/usr/bin/env python3
"""Threshold strategy lab with false-positive control and explainability."""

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
class Segment:
    start: int
    end: int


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


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Threshold strategy experiment and false-positive control")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset dir")
    parser.add_argument("--model-dir", required=True, help="Model artifact dir with model.pt/scaler/training-metrics")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--eval-split", choices=["valid", "train"], default="valid")
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--static-quantiles", default="0.999,0.995,0.99")
    parser.add_argument("--dynamic-quantile", type=float, default=0.995)
    parser.add_argument("--dynamic-lookback", type=int, default=200)
    parser.add_argument("--min-consecutive", type=int, default=2)
    parser.add_argument("--cooldown-windows", type=int, default=3)
    parser.add_argument("--max-gap-windows", type=int, default=1)
    parser.add_argument("--critical-ratio", type=float, default=2.0)
    parser.add_argument("--min-critical-coverage", type=float, default=1.0)
    parser.add_argument("--topk-features", type=int, default=5)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def load_matrix(features_csv: Path, selected_features: list[str]) -> tuple[np.ndarray, list[str], list[str]]:
    with features_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.reader(fp)
        header = next(reader)
        if not header or header[0] != "TIME_POINT":
            raise ValueError("features.csv first column must be TIME_POINT")

        feature_cols = header[1:]
        idx_map = {name: i for i, name in enumerate(feature_cols)}
        missing = [name for name in selected_features if name not in idx_map]
        if missing:
            raise ValueError(f"Model features missing in dataset: {missing[:5]}")

        selected_idx = [idx_map[name] for name in selected_features]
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

    return np.array(rows, dtype=np.float32), selected_features, times


def normalize_with_scaler(matrix: np.ndarray, scaler: dict[str, Any]) -> np.ndarray:
    mean = np.array(scaler["mean"], dtype=np.float32)
    std = np.array(scaler["std"], dtype=np.float32)
    if matrix.shape[1] != mean.shape[0]:
        raise ValueError("Feature dim mismatch with scaler")
    std = np.where(std < 1e-6, 1.0, std)
    filled = np.where(np.isnan(matrix), mean[np.newaxis, :], matrix)
    return ((filled - mean[np.newaxis, :]) / std[np.newaxis, :]).astype(np.float32)


def load_windows(path: Path, times: list[str]) -> list[WindowRecord]:
    out: list[WindowRecord] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            s = int(item["start_idx"])
            e = int(item["end_idx"])
            out.append(
                WindowRecord(
                    window_id=int(item["window_id"]),
                    start_idx=s,
                    end_idx=e,
                    split=str(item["split"]),
                    start_time=times[s],
                    end_time=times[e],
                )
            )
    out.sort(key=lambda x: x.window_id)
    if not out:
        raise ValueError(f"No windows in {path}")
    return out


def score_windows(
    model: torch.nn.Module,
    matrix: np.ndarray,
    windows: list[WindowRecord],
    batch_size: int,
    device: torch.device,
) -> tuple[list[float], np.ndarray]:
    dataset = WindowDataset(matrix, windows)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, drop_last=False)
    scores: list[float] = []
    contrib_rows: list[np.ndarray] = []
    model.eval()
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            recon = model(batch)
            err = (recon - batch) ** 2
            score = torch.mean(err, dim=(1, 2))
            contrib = torch.mean(err, dim=1)
            scores.extend(score.detach().cpu().numpy().astype(float).tolist())
            contrib_rows.extend(contrib.detach().cpu().numpy().astype(float))
    contrib_matrix = np.array(contrib_rows, dtype=np.float64)
    return scores, contrib_matrix


def build_raw_segments(flags: list[bool]) -> list[Segment]:
    segments: list[Segment] = []
    start = None
    for i, flag in enumerate(flags):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            segments.append(Segment(start, i - 1))
            start = None
    if start is not None:
        segments.append(Segment(start, len(flags) - 1))
    return segments


def merge_segments(segments: list[Segment], max_gap: int) -> list[Segment]:
    if not segments:
        return []
    merged: list[Segment] = [segments[0]]
    for seg in segments[1:]:
        last = merged[-1]
        if seg.start - last.end - 1 <= max_gap:
            merged[-1] = Segment(last.start, seg.end)
        else:
            merged.append(seg)
    return merged


def apply_controls(
    raw_flags: list[bool],
    min_consecutive: int,
    cooldown_windows: int,
    max_gap_windows: int,
) -> tuple[list[bool], list[Segment]]:
    raw_segments = build_raw_segments(raw_flags)
    merged = merge_segments(raw_segments, max_gap_windows)
    kept = [seg for seg in merged if seg.end - seg.start + 1 >= min_consecutive]

    after_cooldown: list[Segment] = []
    for seg in kept:
        if not after_cooldown:
            after_cooldown.append(seg)
            continue
        prev = after_cooldown[-1]
        if seg.start - prev.end - 1 <= cooldown_windows:
            continue
        after_cooldown.append(seg)

    flags = [False] * len(raw_flags)
    for seg in after_cooldown:
        for i in range(seg.start, seg.end + 1):
            flags[i] = True
    return flags, after_cooldown


def severity(max_score: float, threshold: float) -> str:
    ratio = max_score / max(threshold, 1e-12)
    if ratio >= 2.0:
        return "high"
    if ratio >= 1.5:
        return "medium"
    return "low"


def strategy_static(train_scores: list[float], eval_scores: list[float], quantile: float) -> tuple[list[float], list[bool]]:
    threshold = float(np.quantile(np.array(train_scores, dtype=np.float64), quantile))
    thresholds = [threshold] * len(eval_scores)
    flags = [s >= threshold for s in eval_scores]
    return thresholds, flags


def strategy_dynamic(
    train_scores: list[float],
    eval_scores: list[float],
    quantile: float,
    lookback: int,
) -> tuple[list[float], list[bool]]:
    history = list(train_scores)
    thresholds: list[float] = []
    flags: list[bool] = []
    for score in eval_scores:
        threshold = float(np.quantile(np.array(history, dtype=np.float64), quantile))
        thresholds.append(threshold)
        flags.append(score >= threshold)
        history.append(score)
        if lookback > 0 and len(history) > lookback:
            history = history[-lookback:]
    return thresholds, flags


def coverage_of_critical(critical_flags: list[bool], kept_flags: list[bool]) -> float:
    total = sum(1 for x in critical_flags if x)
    if total == 0:
        return 1.0
    covered = sum(1 for c, k in zip(critical_flags, kept_flags) if c and k)
    return covered / total


def main() -> int:
    args = parse_args()
    dataset_dir = Path(args.dataset_dir)
    model_dir = Path(args.model_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ckpt = torch.load(model_dir / "model.pt", map_location="cpu")
    scaler = load_json(model_dir / "scaler.json")
    metrics = load_json(model_dir / "training-metrics.json")

    features = list(ckpt.get("features", []))
    if not features:
        raise SystemExit("model.pt has no features")

    matrix_raw, _, times = load_matrix(dataset_dir / "features.csv", features)
    matrix = normalize_with_scaler(matrix_raw, scaler)
    windows = load_windows(dataset_dir / "windows.jsonl", times)

    train_windows = [w for w in windows if w.split == "train"]
    eval_windows = [w for w in windows if w.split == args.eval_split]
    if not train_windows or not eval_windows:
        raise SystemExit(f"Need train and {args.eval_split} windows")

    device = torch.device("cuda" if args.device == "cuda" and torch.cuda.is_available() else "cpu")
    model = LSTMAutoEncoder(
        input_size=int(ckpt["input_size"]),
        hidden_size=int(ckpt["hidden_size"]),
        latent_size=int(ckpt["latent_size"]),
        num_layers=int(ckpt["num_layers"]),
        bidirectional=bool(ckpt.get("bidirectional", False)),
    ).to(device)
    model.load_state_dict(ckpt["state_dict"])

    train_scores, _ = score_windows(model, matrix, train_windows, args.batch_size, device)
    eval_scores, eval_contrib = score_windows(model, matrix, eval_windows, args.batch_size, device)

    baseline_threshold = float(metrics.get("threshold", np.quantile(np.array(train_scores), 0.995)))
    critical_flags = [score >= baseline_threshold * args.critical_ratio for score in eval_scores]

    static_quantiles = [float(x.strip()) for x in args.static_quantiles.split(",") if x.strip()]
    strategies: list[dict[str, Any]] = []

    for q in static_quantiles:
        thresholds, raw_flags = strategy_static(train_scores, eval_scores, q)
        kept_flags, segments = apply_controls(
            raw_flags=raw_flags,
            min_consecutive=args.min_consecutive,
            cooldown_windows=args.cooldown_windows,
            max_gap_windows=args.max_gap_windows,
        )
        strategies.append(
            {
                "strategy_id": f"static_q{str(q).replace('.', '')}",
                "mode": "static",
                "quantile": q,
                "threshold_mean": float(np.mean(np.array(thresholds))),
                "raw_alert_windows": int(sum(raw_flags)),
                "alert_windows": int(sum(kept_flags)),
                "event_count": len(segments),
                "critical_coverage": coverage_of_critical(critical_flags, kept_flags),
                "thresholds": thresholds,
                "raw_flags": raw_flags,
                "kept_flags": kept_flags,
                "segments": segments,
            }
        )

    dynamic_thresholds, dynamic_raw_flags = strategy_dynamic(
        train_scores=train_scores,
        eval_scores=eval_scores,
        quantile=args.dynamic_quantile,
        lookback=args.dynamic_lookback,
    )
    dynamic_kept_flags, dynamic_segments = apply_controls(
        raw_flags=dynamic_raw_flags,
        min_consecutive=args.min_consecutive,
        cooldown_windows=args.cooldown_windows,
        max_gap_windows=args.max_gap_windows,
    )
    strategies.append(
        {
            "strategy_id": f"dynamic_q{str(args.dynamic_quantile).replace('.', '')}_lb{args.dynamic_lookback}",
            "mode": "dynamic",
            "quantile": args.dynamic_quantile,
            "threshold_mean": float(np.mean(np.array(dynamic_thresholds))),
            "raw_alert_windows": int(sum(dynamic_raw_flags)),
            "alert_windows": int(sum(dynamic_kept_flags)),
            "event_count": len(dynamic_segments),
            "critical_coverage": coverage_of_critical(critical_flags, dynamic_kept_flags),
            "thresholds": dynamic_thresholds,
            "raw_flags": dynamic_raw_flags,
            "kept_flags": dynamic_kept_flags,
            "segments": dynamic_segments,
        }
    )

    passed = [s for s in strategies if s["critical_coverage"] >= args.min_critical_coverage]
    candidates = passed if passed else strategies
    selected = sorted(
        candidates,
        key=lambda x: (x["alert_windows"], x["event_count"], -x["critical_coverage"], x["threshold_mean"]),
    )[0]

    event_rows: list[dict[str, Any]] = []
    for idx, seg in enumerate(selected["segments"], start=1):
        win_subset = eval_windows[seg.start : seg.end + 1]
        score_subset = eval_scores[seg.start : seg.end + 1]
        contrib_subset = eval_contrib[seg.start : seg.end + 1]
        contrib_mean = np.mean(contrib_subset, axis=0)
        top_idx = np.argsort(-contrib_mean)[: args.topk_features]
        top_features = [{"feature": features[int(i)], "contrib": float(contrib_mean[int(i)])} for i in top_idx]
        event_rows.append(
            {
                "event_id": idx,
                "start_window_id": win_subset[0].window_id,
                "end_window_id": win_subset[-1].window_id,
                "start_time": win_subset[0].start_time,
                "end_time": win_subset[-1].end_time,
                "window_count": len(win_subset),
                "max_score": float(max(score_subset)),
                "mean_score": float(np.mean(np.array(score_subset, dtype=np.float64))),
                "severity": severity(float(max(score_subset)), float(np.mean(np.array(selected["thresholds"])))),
                "threshold_version": selected["strategy_id"],
                "top_features": top_features,
                "cluster_id": top_features[0]["feature"] if top_features else "unknown",
            }
        )

    cluster_summary: dict[str, dict[str, Any]] = {}
    for event in event_rows:
        cid = event["cluster_id"]
        cluster_summary.setdefault(cid, {"cluster_id": cid, "event_count": 0, "max_score": 0.0})
        cluster_summary[cid]["event_count"] += 1
        cluster_summary[cid]["max_score"] = max(cluster_summary[cid]["max_score"], event["max_score"])

    with (output_dir / "strategy-comparison.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "strategy_id",
                "mode",
                "quantile",
                "threshold_mean",
                "raw_alert_windows",
                "alert_windows",
                "event_count",
                "critical_coverage",
                "selected",
            ]
        )
        for s in strategies:
            writer.writerow(
                [
                    s["strategy_id"],
                    s["mode"],
                    s["quantile"],
                    f"{s['threshold_mean']:.10g}",
                    s["raw_alert_windows"],
                    s["alert_windows"],
                    s["event_count"],
                    f"{s['critical_coverage']:.6f}",
                    1 if s["strategy_id"] == selected["strategy_id"] else 0,
                ]
            )

    strategy_json = []
    for s in strategies:
        strategy_json.append(
            {
                "strategy_id": s["strategy_id"],
                "mode": s["mode"],
                "quantile": s["quantile"],
                "threshold_mean": s["threshold_mean"],
                "raw_alert_windows": s["raw_alert_windows"],
                "alert_windows": s["alert_windows"],
                "event_count": s["event_count"],
                "critical_coverage": s["critical_coverage"],
                "selected": s["strategy_id"] == selected["strategy_id"],
            }
        )
    with (output_dir / "strategy-comparison.json").open("w", encoding="utf-8") as fp:
        json.dump(strategy_json, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    with (output_dir / "selected-strategy.json").open("w", encoding="utf-8") as fp:
        json.dump(
            {
                "strategy_id": selected["strategy_id"],
                "mode": selected["mode"],
                "quantile": selected["quantile"],
                "threshold_mean": selected["threshold_mean"],
                "raw_alert_windows": selected["raw_alert_windows"],
                "alert_windows": selected["alert_windows"],
                "event_count": selected["event_count"],
                "critical_coverage": selected["critical_coverage"],
                "controls": {
                    "min_consecutive": args.min_consecutive,
                    "cooldown_windows": args.cooldown_windows,
                    "max_gap_windows": args.max_gap_windows,
                },
            },
            fp,
            ensure_ascii=False,
            indent=2,
        )
        fp.write("\n")

    with (output_dir / "selected-alert-events.csv").open("w", encoding="utf-8", newline="") as fp:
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
                "threshold_version",
                "cluster_id",
                "top_features",
            ]
        )
        for e in event_rows:
            top = "|".join(f"{x['feature']}:{x['contrib']:.6g}" for x in e["top_features"])
            writer.writerow(
                [
                    e["event_id"],
                    e["start_window_id"],
                    e["end_window_id"],
                    e["start_time"],
                    e["end_time"],
                    e["window_count"],
                    f"{e['max_score']:.10g}",
                    f"{e['mean_score']:.10g}",
                    e["severity"],
                    e["threshold_version"],
                    e["cluster_id"],
                    top,
                ]
            )

    with (output_dir / "selected-alert-events.jsonl").open("w", encoding="utf-8") as fp:
        for e in event_rows:
            fp.write(json.dumps(e, ensure_ascii=False))
            fp.write("\n")

    with (output_dir / "selected-alert-windows.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "window_id",
                "start_time",
                "end_time",
                "score",
                "threshold",
                "is_raw_alert",
                "is_selected_alert",
                "is_critical",
            ]
        )
        for i, w in enumerate(eval_windows):
            writer.writerow(
                [
                    w.window_id,
                    w.start_time,
                    w.end_time,
                    f"{eval_scores[i]:.10g}",
                    f"{selected['thresholds'][i]:.10g}",
                    1 if selected["raw_flags"][i] else 0,
                    1 if selected["kept_flags"][i] else 0,
                    1 if critical_flags[i] else 0,
                ]
            )

    with (output_dir / "cluster-summary.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["cluster_id", "event_count", "max_score"])
        for row in sorted(cluster_summary.values(), key=lambda x: (-x["event_count"], -x["max_score"])):
            writer.writerow([row["cluster_id"], row["event_count"], f"{row['max_score']:.10g}"])

    alert_window_reduction = (
        (selected["raw_alert_windows"] - selected["alert_windows"]) / selected["raw_alert_windows"]
        if selected["raw_alert_windows"] > 0
        else 0.0
    )
    baseline_strategy = next((s for s in strategies if s["strategy_id"] == "static_q0995"), None)
    baseline_alert_windows = int(baseline_strategy["alert_windows"]) if baseline_strategy else int(selected["raw_alert_windows"])
    baseline_reduction = (
        (baseline_alert_windows - selected["alert_windows"]) / baseline_alert_windows
        if baseline_alert_windows > 0
        else 0.0
    )
    summary = {
        "timestamp": now_utc(),
        "dataset_dir": str(dataset_dir),
        "model_dir": str(model_dir),
        "output_dir": str(output_dir),
        "eval_split": args.eval_split,
        "strategy_count": len(strategies),
        "selected_strategy_id": selected["strategy_id"],
        "baseline_strategy_id": "static_q0995",
        "baseline_alert_windows": baseline_alert_windows,
        "raw_alert_windows": selected["raw_alert_windows"],
        "alert_windows_after_control": selected["alert_windows"],
        "alert_window_reduction_ratio": float(alert_window_reduction),
        "alert_reduction_vs_baseline_ratio": float(baseline_reduction),
        "event_count_after_control": selected["event_count"],
        "critical_window_count": int(sum(1 for x in critical_flags if x)),
        "critical_coverage": selected["critical_coverage"],
        "cluster_count": len(cluster_summary),
    }
    with (output_dir / "threshold-lab-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    with (output_dir / "run-config.json").open("w", encoding="utf-8") as fp:
        json.dump(vars(args), fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
