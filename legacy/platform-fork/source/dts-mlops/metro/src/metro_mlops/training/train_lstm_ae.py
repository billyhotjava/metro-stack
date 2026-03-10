#!/usr/bin/env python3
"""Train and evaluate LSTM-AE on metro dataset assets."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

from metro_mlops.models.lstm_autoencoder import LSTMAutoEncoder


@dataclass
class WindowRecord:
    window_id: int
    start_idx: int
    end_idx: int
    split: str


class WindowDataset(Dataset):
    def __init__(self, matrix: np.ndarray, windows: list[WindowRecord]) -> None:
        self.matrix = matrix
        self.windows = windows

    def __len__(self) -> int:
        return len(self.windows)

    def __getitem__(self, idx: int) -> torch.Tensor:
        w = self.windows[idx]
        data = self.matrix[w.start_idx : w.end_idx + 1]
        return torch.from_numpy(data.astype(np.float32))


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train LSTM-AE baseline")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset directory")
    parser.add_argument("--output-dir", required=True, help="Training output directory")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--hidden-size", type=int, default=64)
    parser.add_argument("--latent-size", type=int, default=16)
    parser.add_argument("--num-layers", type=int, default=1)
    parser.add_argument("--bidirectional", action="store_true", help="Enable BiLSTM encoder")
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-5)
    parser.add_argument("--grad-clip", type=float, default=1.0)
    parser.add_argument("--patience", type=int, default=3)
    parser.add_argument("--threshold-quantile", type=float, default=0.995)
    parser.add_argument("--seed", type=int, default=20260220)
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    return parser.parse_args()


def read_selected_features(path: Path) -> list[str]:
    features = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            item = line.strip()
            if item:
                features.append(item)
    if not features:
        raise ValueError(f"No selected features in {path}")
    return features


def read_windows(path: Path) -> list[WindowRecord]:
    windows = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            windows.append(
                WindowRecord(
                    window_id=int(item["window_id"]),
                    start_idx=int(item["start_idx"]),
                    end_idx=int(item["end_idx"]),
                    split=str(item["split"]),
                )
            )
    if not windows:
        raise ValueError(f"No windows loaded from {path}")
    return windows


def load_feature_matrix(features_csv: Path, selected_features: list[str]) -> tuple[np.ndarray, list[str]]:
    with features_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.reader(fp)
        header = next(reader)
        if not header or header[0] != "TIME_POINT":
            raise ValueError("features.csv first column must be TIME_POINT")

        feature_cols = header[1:]
        index_map = {name: idx for idx, name in enumerate(feature_cols)}
        selected_idx = []
        not_found = []
        for name in selected_features:
            if name in index_map:
                selected_idx.append(index_map[name])
            else:
                not_found.append(name)

        if not selected_idx:
            raise ValueError("No selected feature exists in features.csv")

        rows: list[list[float]] = []
        for row in reader:
            data = []
            cells = row[1:]
            for i in selected_idx:
                val = cells[i].strip() if i < len(cells) else ""
                if val == "":
                    data.append(math.nan)
                else:
                    data.append(float(val))
            rows.append(data)

    matrix = np.array(rows, dtype=np.float32)
    found_features = [feature_cols[i] for i in selected_idx]

    if not_found:
        print(f"WARN: selected features missing in matrix: {len(not_found)}")

    return matrix, found_features


def normalize_with_train_stats(matrix: np.ndarray, train_windows: list[WindowRecord]) -> tuple[np.ndarray, dict[str, Any]]:
    train_last_idx = max(w.end_idx for w in train_windows)
    train_slice = matrix[: train_last_idx + 1]

    mean = np.nanmean(train_slice, axis=0)
    std = np.nanstd(train_slice, axis=0)
    std = np.where(std < 1e-6, 1.0, std)

    filled = np.where(np.isnan(matrix), mean[np.newaxis, :], matrix)
    norm = (filled - mean[np.newaxis, :]) / std[np.newaxis, :]

    stats = {
        "train_last_idx": int(train_last_idx),
        "feature_mean": mean.astype(float).tolist(),
        "feature_std": std.astype(float).tolist(),
    }
    return norm.astype(np.float32), stats


def mse_per_window(model: nn.Module, loader: DataLoader, device: torch.device) -> list[float]:
    model.eval()
    scores: list[float] = []
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            recon = model(batch)
            err = torch.mean((recon - batch) ** 2, dim=(1, 2))
            scores.extend(err.detach().cpu().numpy().astype(float).tolist())
    return scores


def write_scores(path: Path, windows: list[WindowRecord], scores: list[float]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["window_id", "start_idx", "end_idx", "split", "score"])
        for w, s in zip(windows, scores):
            writer.writerow([w.window_id, w.start_idx, w.end_idx, w.split, f"{s:.10g}"])


def main() -> int:
    args = parse_args()
    set_seed(args.seed)

    dataset_dir = Path(args.dataset_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    features_csv = dataset_dir / "features.csv"
    windows_jsonl = dataset_dir / "windows.jsonl"
    selected_features_file = dataset_dir / "selected-features.txt"

    if not features_csv.exists() or not windows_jsonl.exists():
        raise SystemExit("dataset-dir must contain features.csv and windows.jsonl")
    if not selected_features_file.exists():
        raise SystemExit("dataset-dir must contain selected-features.txt")

    dataset_summary_path = dataset_dir / "dataset-summary.json"
    dataset_id = ""
    config_hash = ""
    if dataset_summary_path.exists():
        with dataset_summary_path.open("r", encoding="utf-8") as fp:
            dataset_summary = json.load(fp)
        dataset_id = str(dataset_summary.get("dataset_id", ""))
        config_hash = str(dataset_summary.get("config_hash", ""))

    selected_features = read_selected_features(selected_features_file)
    windows = read_windows(windows_jsonl)
    train_windows = [w for w in windows if w.split == "train"]
    valid_windows = [w for w in windows if w.split == "valid"]

    matrix, active_features = load_feature_matrix(features_csv, selected_features)
    norm_matrix, scaler = normalize_with_train_stats(matrix, train_windows)

    train_ds = WindowDataset(norm_matrix, train_windows)
    valid_ds = WindowDataset(norm_matrix, valid_windows)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, drop_last=False)
    valid_loader = DataLoader(valid_ds, batch_size=args.batch_size, shuffle=False, drop_last=False)

    device = torch.device("cuda" if args.device == "cuda" and torch.cuda.is_available() else "cpu")

    model = LSTMAutoEncoder(
        input_size=norm_matrix.shape[1],
        hidden_size=args.hidden_size,
        latent_size=args.latent_size,
        num_layers=args.num_layers,
        bidirectional=args.bidirectional,
    ).to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    criterion = nn.MSELoss()

    history: list[dict[str, float]] = []
    best_state: dict[str, Any] | None = None
    best_valid = float("inf")
    no_improve = 0

    for epoch in range(1, args.epochs + 1):
        model.train()
        train_loss_sum = 0.0
        train_count = 0

        for batch in train_loader:
            batch = batch.to(device)
            optimizer.zero_grad(set_to_none=True)
            recon = model(batch)
            loss = criterion(recon, batch)
            if not torch.isfinite(loss):
                raise SystemExit(f"Non-finite loss encountered at epoch={epoch}")
            loss.backward()
            if args.grad_clip > 0:
                nn.utils.clip_grad_norm_(model.parameters(), max_norm=args.grad_clip)
            optimizer.step()
            train_loss_sum += float(loss.item()) * batch.size(0)
            train_count += batch.size(0)

        train_loss = train_loss_sum / max(train_count, 1)

        model.eval()
        valid_loss_sum = 0.0
        valid_count = 0
        with torch.no_grad():
            for batch in valid_loader:
                batch = batch.to(device)
                recon = model(batch)
                loss = criterion(recon, batch)
                valid_loss_sum += float(loss.item()) * batch.size(0)
                valid_count += batch.size(0)
        valid_loss = valid_loss_sum / max(valid_count, 1)

        history.append({"epoch": epoch, "train_loss": train_loss, "valid_loss": valid_loss})
        print(f"epoch={epoch} train_loss={train_loss:.6f} valid_loss={valid_loss:.6f}")

        if valid_loss < best_valid:
            best_valid = valid_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= args.patience:
                print(f"early_stop epoch={epoch} patience={args.patience}")
                break

    if best_state is None:
        raise SystemExit("Training failed: no best state")

    model.load_state_dict(best_state)

    train_eval_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=False, drop_last=False)
    valid_eval_loader = DataLoader(valid_ds, batch_size=args.batch_size, shuffle=False, drop_last=False)

    train_scores = mse_per_window(model, train_eval_loader, device)
    valid_scores = mse_per_window(model, valid_eval_loader, device)

    threshold = float(np.quantile(np.array(train_scores, dtype=np.float64), args.threshold_quantile))

    write_scores(output_dir / "train-scores.csv", train_windows, train_scores)
    write_scores(output_dir / "valid-scores.csv", valid_windows, valid_scores)

    torch.save(
        {
            "state_dict": model.state_dict(),
            "input_size": norm_matrix.shape[1],
            "hidden_size": args.hidden_size,
            "latent_size": args.latent_size,
            "num_layers": args.num_layers,
            "bidirectional": bool(args.bidirectional),
            "features": active_features,
        },
        output_dir / "model.pt",
    )

    with (output_dir / "scaler.json").open("w", encoding="utf-8") as fp:
        json.dump(
            {
                "features": active_features,
                "mean": scaler["feature_mean"],
                "std": scaler["feature_std"],
                "train_last_idx": scaler["train_last_idx"],
            },
            fp,
            ensure_ascii=False,
            indent=2,
        )
        fp.write("\n")

    metrics = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "run_id": datetime.now(timezone.utc).strftime("train-%Y%m%dT%H%M%SZ"),
        "dataset_dir": str(dataset_dir),
        "dataset_id": dataset_id,
        "dataset_config_hash": config_hash,
        "output_dir": str(output_dir),
        "device": str(device),
        "seed": args.seed,
        "epochs_config": args.epochs,
        "batch_size": args.batch_size,
        "hidden_size": args.hidden_size,
        "latent_size": args.latent_size,
        "num_layers": args.num_layers,
        "bidirectional": bool(args.bidirectional),
        "lr": args.lr,
        "weight_decay": args.weight_decay,
        "grad_clip": args.grad_clip,
        "patience": args.patience,
        "threshold_quantile": args.threshold_quantile,
        "threshold": threshold,
        "feature_count": len(active_features),
        "train_windows": len(train_windows),
        "valid_windows": len(valid_windows),
        "history": history,
        "best_valid_loss": best_valid,
        "train_score_mean": float(np.mean(train_scores)),
        "train_score_p95": float(np.quantile(np.array(train_scores), 0.95)),
        "valid_score_mean": float(np.mean(valid_scores)),
        "valid_score_p95": float(np.quantile(np.array(valid_scores), 0.95)),
        "valid_alert_count": int(sum(1 for s in valid_scores if s >= threshold)),
    }

    with (output_dir / "training-metrics.json").open("w", encoding="utf-8") as fp:
        json.dump(metrics, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    with (output_dir / "run-config.json").open("w", encoding="utf-8") as fp:
        json.dump(vars(args), fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
