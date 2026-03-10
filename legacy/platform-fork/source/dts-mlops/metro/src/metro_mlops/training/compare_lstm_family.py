#!/usr/bin/env python3
"""Compare LSTM family variants under a unified training budget."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class Candidate:
    name: str
    hidden_size: int
    latent_size: int
    num_layers: int
    bidirectional: bool


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare LSTM family candidates")
    parser.add_argument("--dataset-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=0.001)
    parser.add_argument("--weight-decay", type=float, default=1e-5)
    parser.add_argument("--patience", type=int, default=2)
    parser.add_argument("--threshold-quantile", type=float, default=0.995)
    parser.add_argument("--seed", type=int, default=20260220)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--python-bin", default=sys.executable)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    candidates = [
        Candidate("lstm_ae_baseline", hidden_size=64, latent_size=16, num_layers=1, bidirectional=False),
        Candidate("lstm_ae_stacked", hidden_size=64, latent_size=16, num_layers=2, bidirectional=False),
        Candidate("bilstm_ae", hidden_size=64, latent_size=16, num_layers=1, bidirectional=True),
    ]

    rows: list[dict[str, Any]] = []

    for candidate in candidates:
        run_dir = output_dir / candidate.name
        run_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            args.python_bin,
            "-m",
            "metro_mlops.training.train_lstm_ae",
            "--dataset-dir",
            args.dataset_dir,
            "--output-dir",
            str(run_dir),
            "--epochs",
            str(args.epochs),
            "--batch-size",
            str(args.batch_size),
            "--hidden-size",
            str(candidate.hidden_size),
            "--latent-size",
            str(candidate.latent_size),
            "--num-layers",
            str(candidate.num_layers),
            "--lr",
            str(args.lr),
            "--weight-decay",
            str(args.weight_decay),
            "--patience",
            str(args.patience),
            "--threshold-quantile",
            str(args.threshold_quantile),
            "--seed",
            str(args.seed),
            "--device",
            args.device,
        ]
        if candidate.bidirectional:
            cmd.append("--bidirectional")

        proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
        (run_dir / "run.log").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")

        if proc.returncode != 0:
            rows.append(
                {
                    "candidate": candidate.name,
                    "status": "failed",
                    "return_code": proc.returncode,
                    "best_valid_loss": None,
                    "valid_score_p95": None,
                    "valid_alert_count": None,
                    "bidirectional": candidate.bidirectional,
                    "num_layers": candidate.num_layers,
                    "hidden_size": candidate.hidden_size,
                    "latent_size": candidate.latent_size,
                    "run_dir": str(run_dir),
                }
            )
            continue

        metrics = load_json(run_dir / "training-metrics.json")
        rows.append(
            {
                "candidate": candidate.name,
                "status": "ok",
                "return_code": 0,
                "best_valid_loss": metrics.get("best_valid_loss"),
                "valid_score_p95": metrics.get("valid_score_p95"),
                "valid_alert_count": metrics.get("valid_alert_count"),
                "bidirectional": candidate.bidirectional,
                "num_layers": candidate.num_layers,
                "hidden_size": candidate.hidden_size,
                "latent_size": candidate.latent_size,
                "run_dir": str(run_dir),
            }
        )

    success_rows = [x for x in rows if x["status"] == "ok"]
    if not success_rows:
        raise SystemExit("All family comparison candidates failed")

    success_rows.sort(key=lambda x: (float(x["best_valid_loss"]), float(x["valid_score_p95"])))
    best = success_rows[0]

    csv_path = output_dir / "family-comparison.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "timestamp": now_utc(),
        "dataset_dir": args.dataset_dir,
        "output_dir": str(output_dir),
        "candidate_count": len(candidates),
        "successful_count": len(success_rows),
        "best_candidate": best,
    }
    with (output_dir / "family-comparison-summary.json").open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    best_env = (
        f"HIDDEN_SIZE={best['hidden_size']} LATENT_SIZE={best['latent_size']} NUM_LAYERS={best['num_layers']} "
        f"BIDIRECTIONAL={'1' if best['bidirectional'] else '0'}"
    )
    with (output_dir / "apply-best-family-config.sh").open("w", encoding="utf-8") as fp:
        fp.write("#!/usr/bin/env bash\n")
        fp.write("set -euo pipefail\n")
        fp.write(best_env + "\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
