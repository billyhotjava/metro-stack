#!/usr/bin/env python3
"""Hyperparameter search using weak-label proxy metrics and target score alignment."""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LSTM hyperparameter search towards target proxy score")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--weak-label-window-file", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--patience", type=int, default=2)
    parser.add_argument("--threshold-quantile", type=float, default=0.995)
    parser.add_argument("--target-score", type=float, default=0.677)
    parser.add_argument("--max-trials", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20260220)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--python-bin", default=sys.executable)
    return parser.parse_args()


def load_labels(path: Path) -> dict[int, int]:
    out: dict[int, int] = {}
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            label = int(row["weak_label"])
            if label == -1:
                continue
            out[int(row["window_id"])] = label
    return out


def eval_proxy_metrics(window_scores_csv: Path, labels: dict[int, int]) -> dict[str, Any]:
    tp = fp_count = fn = tn = 0
    with window_scores_csv.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            window_id = int(row["window_id"])
            if window_id not in labels:
                continue
            true = labels[window_id]
            pred = int(row["is_alert"])
            if pred == 1 and true == 1:
                tp += 1
            elif pred == 1 and true == 0:
                fp_count += 1
            elif pred == 0 and true == 1:
                fn += 1
            else:
                tn += 1

    labeled = tp + fp_count + fn + tn
    precision = tp / max(tp + fp_count, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 0.0 if precision + recall == 0 else (2 * precision * recall) / (precision + recall)
    acc = (tp + tn) / max(labeled, 1)

    return {
        "labeled_window_count": labeled,
        "tp": tp,
        "fp": fp_count,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "proxy_accuracy": acc,
    }


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    labels = load_labels(Path(args.weak_label_window_file))
    if not labels:
        raise SystemExit("No usable weak labels found")

    hidden_list = [32, 64]
    latent_list = [8, 16]
    layer_list = [1, 2]
    bidir_list = [False, True]
    lr_list = [1e-3, 5e-4]

    combos = list(itertools.product(hidden_list, latent_list, layer_list, bidir_list, lr_list))
    combos = combos[: max(args.max_trials, 1)]

    rows: list[dict[str, Any]] = []

    for idx, (hidden, latent, layers, bidir, lr) in enumerate(combos, start=1):
        trial_id = f"trial-{idx:02d}"
        trial_dir = output_dir / trial_id
        train_dir = trial_dir / "train"
        score_dir = trial_dir / "score"
        train_dir.mkdir(parents=True, exist_ok=True)
        score_dir.mkdir(parents=True, exist_ok=True)

        train_cmd = [
            args.python_bin,
            "-m",
            "metro_mlops.training.train_lstm_ae",
            "--dataset-dir",
            args.dataset_dir,
            "--output-dir",
            str(train_dir),
            "--epochs",
            str(args.epochs),
            "--batch-size",
            str(args.batch_size),
            "--hidden-size",
            str(hidden),
            "--latent-size",
            str(latent),
            "--num-layers",
            str(layers),
            "--lr",
            str(lr),
            "--weight-decay",
            "1e-5",
            "--patience",
            str(args.patience),
            "--threshold-quantile",
            str(args.threshold_quantile),
            "--seed",
            str(args.seed + idx),
            "--device",
            args.device,
        ]
        if bidir:
            train_cmd.append("--bidirectional")

        train_proc = subprocess.run(train_cmd, check=False, capture_output=True, text=True)
        (trial_dir / "train.log").write_text(train_proc.stdout + "\n" + train_proc.stderr, encoding="utf-8")

        if train_proc.returncode != 0:
            rows.append(
                {
                    "trial_id": trial_id,
                    "status": "train_failed",
                    "hidden_size": hidden,
                    "latent_size": latent,
                    "num_layers": layers,
                    "bidirectional": bidir,
                    "lr": lr,
                    "proxy_accuracy": None,
                    "proxy_f1": None,
                    "target_gap": None,
                    "objective": None,
                }
            )
            continue

        score_cmd = [
            args.python_bin,
            "-m",
            "metro_mlops.scoring.offline_score_alerts",
            "--dataset-dir",
            args.dataset_dir,
            "--model-dir",
            str(train_dir),
            "--output-dir",
            str(score_dir),
            "--split",
            "valid",
            "--batch-size",
            "128",
        ]
        score_proc = subprocess.run(score_cmd, check=False, capture_output=True, text=True)
        (trial_dir / "score.log").write_text(score_proc.stdout + "\n" + score_proc.stderr, encoding="utf-8")

        if score_proc.returncode != 0:
            rows.append(
                {
                    "trial_id": trial_id,
                    "status": "score_failed",
                    "hidden_size": hidden,
                    "latent_size": latent,
                    "num_layers": layers,
                    "bidirectional": bidir,
                    "lr": lr,
                    "proxy_accuracy": None,
                    "proxy_f1": None,
                    "target_gap": None,
                    "objective": None,
                }
            )
            continue

        proxy = eval_proxy_metrics(score_dir / "window-scores.csv", labels)
        target_gap = abs(proxy["proxy_accuracy"] - args.target_score)
        objective = proxy["proxy_accuracy"] - target_gap * 0.5

        rows.append(
            {
                "trial_id": trial_id,
                "status": "ok",
                "hidden_size": hidden,
                "latent_size": latent,
                "num_layers": layers,
                "bidirectional": bidir,
                "lr": lr,
                "proxy_accuracy": round(proxy["proxy_accuracy"], 6),
                "proxy_f1": round(proxy["f1"], 6),
                "target_gap": round(target_gap, 6),
                "objective": round(objective, 6),
                "labeled_window_count": proxy["labeled_window_count"],
                "train_dir": str(train_dir),
                "score_dir": str(score_dir),
            }
        )

    success = [x for x in rows if x["status"] == "ok"]
    if not success:
        raise SystemExit("No successful hyperparameter trial")

    success.sort(key=lambda x: (x["target_gap"], -x["proxy_accuracy"], -x["proxy_f1"]))
    best = success[0]

    csv_path = output_dir / "candidate-results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    top_candidates = {"timestamp": now_utc(), "rows": success[:5]}
    with (output_dir / "top-candidates.json").open("w", encoding="utf-8") as fp:
        json.dump(top_candidates, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    best_config = {
        "timestamp": now_utc(),
        "target_score": args.target_score,
        "recommended": best,
    }
    with (output_dir / "best-config.json").open("w", encoding="utf-8") as fp:
        json.dump(best_config, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    apply_cmd = (
        f'HIDDEN_SIZE={best["hidden_size"]} LATENT_SIZE={best["latent_size"]} '
        f'NUM_LAYERS={best["num_layers"]} '
        f'LR={best["lr"]} '
        f'BIDIRECTIONAL={1 if best["bidirectional"] else 0} '
        f'bash source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh "{args.dataset_dir}"'
    )
    with (output_dir / "apply-best-config.sh").open("w", encoding="utf-8") as fp:
        fp.write("#!/usr/bin/env bash\nset -euo pipefail\n")
        fp.write(apply_cmd + "\n")

    summary = {
        "timestamp": now_utc(),
        "dataset_dir": args.dataset_dir,
        "weak_label_window_file": args.weak_label_window_file,
        "target_score": args.target_score,
        "trial_count": len(combos),
        "success_count": len(success),
        "best": best,
        "output_dir": str(output_dir),
    }
    with (output_dir / "tuning-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
