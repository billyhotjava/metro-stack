#!/usr/bin/env python3
"""Build LSTM-AE dataset assets from metro .xls files (general sheet)."""

from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


@dataclass
class GeneralFileData:
    file: str
    rows: int
    cols: int
    features: list[str]
    feature_count: int
    time_min: str | None
    time_max: str | None
    size_bytes: int
    modified_at: str


def load_xlrd():
    try:
        import xlrd  # type: ignore

        return xlrd
    except Exception as exc:  # pragma: no cover
        raise SystemExit(
            "xlrd is required. Run run-p0-01-baseline.sh once to bootstrap environment."
        ) from exc


def is_iso_ts(value: Any) -> bool:
    return bool(ISO_TS.match(str(value).strip()))


def parse_numeric(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        return float(value)

    text = str(value).strip()
    if not text:
        return None

    match = NUM_RE.search(text)
    if not match:
        return None

    try:
        return float(match.group(0))
    except ValueError:
        return None


def parse_time(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S")


def short_hash(payload: dict[str, Any], length: int = 16) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:length]


def default_artifact_root() -> Path:
    value = os.getenv("METRO_ARTIFACT_ROOT", "").strip()
    if value:
        return Path(value).resolve()
    return Path(__file__).resolve().parents[4] / "runtime" / "artifacts"


def percentile(sorted_values: list[int], ratio: float) -> int:
    if not sorted_values:
        return 0
    idx = min(max(int(round((len(sorted_values) - 1) * ratio)), 0), len(sorted_values) - 1)
    return sorted_values[idx]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build LSTM-AE dataset from metro xls")
    parser.add_argument(
        "--data-dir",
        default="/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708",
        help="Directory containing .xls files",
    )
    parser.add_argument(
        "--out-dir",
        default=str(default_artifact_root() / "p0-02"),
        help="Output directory",
    )
    parser.add_argument("--window-size", type=int, default=120, help="Window size")
    parser.add_argument("--stride", type=int, default=20, help="Stride")
    parser.add_argument("--train-ratio", type=float, default=0.8, help="Train split ratio by time order")
    parser.add_argument(
        "--max-missing-ratio",
        type=float,
        default=0.8,
        help="Feature keep threshold by missing ratio (0~1)",
    )
    args = parser.parse_args()

    if args.window_size <= 1:
        raise SystemExit("window-size must be > 1")
    if args.stride <= 0:
        raise SystemExit("stride must be > 0")
    if not (0.5 <= args.train_ratio <= 0.95):
        raise SystemExit("train-ratio must be within [0.5, 0.95]")
    if not (0.0 <= args.max_missing_ratio <= 1.0):
        raise SystemExit("max-missing-ratio must be within [0, 1]")

    os.makedirs(args.out_dir, exist_ok=True)

    xlrd_mod = load_xlrd()
    xls_files = sorted(glob.glob(os.path.join(args.data_dir, "*.xls")))
    if not xls_files:
        raise SystemExit(f"No .xls files found in {args.data_dir}")

    all_features: set[str] = set()
    file_infos: list[GeneralFileData] = []
    rows: list[tuple[str, dict[str, float]]] = []
    file_feature_sets: dict[str, set[str]] = {}

    for path in xls_files:
        wb = xlrd_mod.open_workbook(path, on_demand=True)
        if "general" not in wb.sheet_names():
            continue
        sh = wb.sheet_by_name("general")
        if sh.nrows == 0:
            continue

        if str(sh.cell_value(0, 0)).strip() != "TIME_POINT":
            continue

        file_features = [str(sh.cell_value(0, c)).strip() for c in range(1, sh.ncols) if str(sh.cell_value(0, c)).strip()]
        feature_cols = {f: idx + 1 for idx, f in enumerate(file_features)}
        all_features.update(file_features)
        file_name = os.path.basename(path)
        file_feature_sets[file_name] = set(file_features)

        file_times: list[str] = []

        for r in range(1, sh.nrows):
            ts = str(sh.cell_value(r, 0)).strip()
            if not is_iso_ts(ts):
                continue
            file_times.append(ts)
            values: dict[str, float] = {}
            for f, c in feature_cols.items():
                num = parse_numeric(sh.cell_value(r, c))
                if num is not None:
                    values[f] = num
            rows.append((ts, values))

        stat = os.stat(path)
        file_infos.append(
            GeneralFileData(
                file=file_name,
                rows=sh.nrows,
                cols=sh.ncols,
                features=file_features,
                feature_count=len(file_features),
                time_min=min(file_times) if file_times else None,
                time_max=max(file_times) if file_times else None,
                size_bytes=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%dT%H:%M:%S"),
            )
        )

    features = sorted(all_features)
    if not rows:
        raise SystemExit("No valid general rows found")

    rows.sort(key=lambda item: item[0])

    dataset_config = {
        "data_dir": args.data_dir,
        "window_size": args.window_size,
        "stride": args.stride,
        "train_ratio": args.train_ratio,
        "max_missing_ratio": args.max_missing_ratio,
        "feature_union_count": len(features),
        "file_count": len(file_infos),
    }
    config_hash = short_hash(dataset_config, length=16)
    source_fingerprint = short_hash(
        {
            "files": [
                {
                    "file": info.file,
                    "size_bytes": info.size_bytes,
                    "modified_at": info.modified_at,
                    "rows": info.rows,
                    "cols": info.cols,
                    "feature_count": info.feature_count,
                }
                for info in file_infos
            ]
        },
        length=16,
    )
    dataset_id = f"metro-lstm-ae-v2-{source_fingerprint}-{config_hash}"

    feature_presence = []
    for feature in features:
        present_files = sorted([info.file for info in file_infos if feature in file_feature_sets.get(info.file, set())])
        feature_presence.append(
            {
                "feature": feature,
                "present_file_count": len(present_files),
                "coverage_ratio": round(len(present_files) / max(len(file_infos), 1), 4),
                "present_files": present_files,
            }
        )

    features_csv = os.path.join(args.out_dir, "features.csv")
    missing_counter = Counter({f: 0 for f in features})
    value_stats = {
        f: {
            "count": 0,
            "sum": 0.0,
            "sum_sq": 0.0,
            "min": None,
            "max": None,
        }
        for f in features
    }
    active_feature_count_per_row: list[int] = []

    with open(features_csv, "w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["TIME_POINT", *features])
        for ts, values in rows:
            active_feature_count_per_row.append(len(values))
            line = [ts]
            for f in features:
                if f in values:
                    value = values[f]
                    line.append(f"{value:.10g}")
                    stat = value_stats[f]
                    stat["count"] += 1
                    stat["sum"] += value
                    stat["sum_sq"] += value * value
                    stat["min"] = value if stat["min"] is None else min(stat["min"], value)
                    stat["max"] = value if stat["max"] is None else max(stat["max"], value)
                else:
                    line.append("")
                    missing_counter[f] += 1
            writer.writerow(line)

    n = len(rows)
    train_cut = int(n * args.train_ratio)
    windows_jsonl = os.path.join(args.out_dir, "windows.jsonl")

    window_count = 0
    train_window_count = 0
    valid_window_count = 0

    with open(windows_jsonl, "w", encoding="utf-8") as fp:
        for start in range(0, n - args.window_size + 1, args.stride):
            end = start + args.window_size - 1
            split = "train" if (end + 1) <= train_cut else "valid"
            item = {
                "window_id": window_count,
                "start_idx": start,
                "end_idx": end,
                "start_time": rows[start][0],
                "end_time": rows[end][0],
                "split": split,
            }
            fp.write(json.dumps(item, ensure_ascii=False) + "\n")
            window_count += 1
            if split == "train":
                train_window_count += 1
            else:
                valid_window_count += 1

    missing_ratios = {f: (missing_counter[f] / n) for f in features}
    selected_features = [f for f in features if missing_ratios[f] <= args.max_missing_ratio]

    selected_features_txt = os.path.join(args.out_dir, "selected-features.txt")
    with open(selected_features_txt, "w", encoding="utf-8") as fp:
        for f in selected_features:
            fp.write(f + "\n")

    missing_top = sorted(
        ((f, missing_ratios[f]) for f in features),
        key=lambda x: x[1],
        reverse=True,
    )[:20]

    feature_metrics = []
    outlier_counts: Counter[str] = Counter()
    zscore_threshold = 4.0

    for feature, stat in value_stats.items():
        count = int(stat["count"])
        if count <= 1:
            feature_metrics.append(
                {
                    "feature": feature,
                    "count": count,
                    "mean": None,
                    "std": None,
                    "min": stat["min"],
                    "max": stat["max"],
                }
            )
            continue
        mean = stat["sum"] / count
        var = max((stat["sum_sq"] / count) - (mean * mean), 0.0)
        std = math.sqrt(var)
        feature_metrics.append(
            {
                "feature": feature,
                "count": count,
                "mean": round(mean, 8),
                "std": round(std, 8),
                "min": stat["min"],
                "max": stat["max"],
            }
        )

    metric_map = {item["feature"]: item for item in feature_metrics}
    for _, values in rows:
        for feature, value in values.items():
            metric = metric_map.get(feature)
            if not metric:
                continue
            mean = metric["mean"]
            std = metric["std"]
            if mean is None or std is None or std == 0:
                continue
            z = abs((value - float(mean)) / float(std))
            if z >= zscore_threshold:
                outlier_counts[feature] += 1

    outlier_top20 = [
        {"feature": feature, "outlier_count": count}
        for feature, count in outlier_counts.most_common(20)
    ]

    sorted_active = sorted(active_feature_count_per_row)
    sparsity_summary = {
        "active_feature_count_min": sorted_active[0] if sorted_active else 0,
        "active_feature_count_p10": percentile(sorted_active, 0.1),
        "active_feature_count_p50": percentile(sorted_active, 0.5),
        "active_feature_count_p90": percentile(sorted_active, 0.9),
        "active_feature_count_max": sorted_active[-1] if sorted_active else 0,
    }

    file_time_segments = sorted(
        [
            {"file": info.file, "time_min": info.time_min, "time_max": info.time_max}
            for info in file_infos
            if info.time_min and info.time_max
        ],
        key=lambda x: x["time_min"],
    )
    segment_gaps = []
    for idx in range(len(file_time_segments) - 1):
        current = file_time_segments[idx]
        nxt = file_time_segments[idx + 1]
        gap_sec = int((parse_time(nxt["time_min"]) - parse_time(current["time_max"])).total_seconds())
        segment_gaps.append(
            {
                "from_file": current["file"],
                "to_file": nxt["file"],
                "gap_seconds": gap_sec,
            }
        )

    dataset_config_out = {
        "dataset_id": dataset_id,
        "config_hash": config_hash,
        "source_fingerprint": source_fingerprint,
        **dataset_config,
    }
    dataset_config_path = os.path.join(args.out_dir, "dataset-config.json")
    with open(dataset_config_path, "w", encoding="utf-8") as fp:
        json.dump(dataset_config_out, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    feature_map_path = os.path.join(args.out_dir, "feature-map.json")
    with open(feature_map_path, "w", encoding="utf-8") as fp:
        json.dump(
            {
                "dataset_id": dataset_id,
                "feature_count_union": len(features),
                "feature_presence": feature_presence,
            },
            fp,
            ensure_ascii=False,
            indent=2,
        )
        fp.write("\n")

    summary = {
        "dataset_id": dataset_id,
        "config_hash": config_hash,
        "source_fingerprint": source_fingerprint,
        "data_dir": args.data_dir,
        "out_dir": args.out_dir,
        "dataset_config_file": dataset_config_path,
        "files": [
            {
                "file": info.file,
                "rows": info.rows,
                "cols": info.cols,
                "feature_count": len(info.features),
                "time_min": info.time_min,
                "time_max": info.time_max,
                "size_bytes": info.size_bytes,
                "modified_at": info.modified_at,
            }
            for info in file_infos
        ],
        "row_count": n,
        "feature_count": len(features),
        "window_size": args.window_size,
        "stride": args.stride,
        "window_count": window_count,
        "train_ratio": args.train_ratio,
        "train_window_count": train_window_count,
        "valid_window_count": valid_window_count,
        "max_missing_ratio": args.max_missing_ratio,
        "selected_feature_count": len(selected_features),
        "selected_features_file": selected_features_txt,
        "time_min": rows[0][0],
        "time_max": rows[-1][0],
        "segment_gaps": segment_gaps,
        "features_csv": features_csv,
        "feature_map_file": feature_map_path,
        "windows_jsonl": windows_jsonl,
        "missing_ratio_all": [{"feature": f, "missing_ratio": round(missing_ratios[f], 6)} for f in features],
        "missing_ratio_top20": [{"feature": f, "missing_ratio": round(r, 6)} for f, r in missing_top],
        "feature_metrics_top20_by_std": sorted(
            [
                {
                    "feature": item["feature"],
                    "count": item["count"],
                    "std": item["std"],
                    "mean": item["mean"],
                }
                for item in feature_metrics
                if item["std"] is not None
            ],
            key=lambda x: x["std"],
            reverse=True,
        )[:20],
        "outlier_feature_top20_z4": outlier_top20,
        "row_sparsity_summary": sparsity_summary,
    }

    with open(os.path.join(args.out_dir, "dataset-summary.json"), "w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
