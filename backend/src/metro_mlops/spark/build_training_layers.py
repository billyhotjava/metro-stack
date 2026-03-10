#!/usr/bin/env python3
"""Build Spark training layers from P0 dataset artifacts."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Spark batch training layers")
    parser.add_argument("--dataset-dir", required=True, help="P0-02 dataset dir")
    parser.add_argument("--output-dir", required=True, help="P1-01 spark output dir")
    parser.add_argument("--split", choices=["all", "train", "valid"], default="all")
    parser.add_argument("--window-id-start", type=int, default=None)
    parser.add_argument("--window-id-end", type=int, default=None)
    parser.add_argument("--master", default="local[*]")
    parser.add_argument("--app-name", default="metro-p1-01-spark-batch")
    parser.add_argument("--shuffle-partitions", type=int, default=32)
    parser.add_argument("--driver-memory", default="2g")
    parser.add_argument("--executor-memory", default="2g")
    parser.add_argument("--executor-cores", type=int, default=2)
    return parser.parse_args()


def read_selected_features(path: Path) -> list[str]:
    out: list[str] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            v = line.strip()
            if v:
                out.append(v)
    if not out:
        raise ValueError(f"No selected features in {path}")
    return out


def main() -> int:
    args = parse_args()
    dataset_dir = Path(args.dataset_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    features_csv = dataset_dir / "features.csv"
    windows_jsonl = dataset_dir / "windows.jsonl"
    selected_features_file = dataset_dir / "selected-features.txt"
    dataset_summary = dataset_dir / "dataset-summary.json"

    if not features_csv.exists() or not windows_jsonl.exists() or not selected_features_file.exists():
        raise SystemExit("dataset-dir must contain features.csv/windows.jsonl/selected-features.txt")

    selected_features = read_selected_features(selected_features_file)

    try:
        from pyspark.sql import SparkSession, Window, functions as F
    except ImportError as exc:
        raise SystemExit("pyspark is required. Install from requirements.txt first.") from exc

    spark = (
        SparkSession.builder.appName(args.app_name)
        .master(args.master)
        .config("spark.sql.shuffle.partitions", str(args.shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.memory", args.driver_memory)
        .config("spark.executor.memory", args.executor_memory)
        .config("spark.executor.cores", str(args.executor_cores))
        .getOrCreate()
    )

    try:
        raw_df = spark.read.option("header", "true").csv(str(features_csv))
        if "TIME_POINT" not in raw_df.columns:
            raise ValueError("features.csv first column TIME_POINT not found")

        selected_existing = [c for c in selected_features if c in raw_df.columns]
        selected_missing = [c for c in selected_features if c not in raw_df.columns]
        if not selected_existing:
            raise ValueError("No selected features found in features.csv")

        safe_cols: list[str] = []
        mapped_exprs = [F.col("TIME_POINT")]
        feature_map: list[dict[str, str]] = []
        for idx, name in enumerate(selected_existing):
            safe = f"f_{idx:04d}"
            safe_cols.append(safe)
            mapped_exprs.append(
                F.when(F.trim(F.col(f"`{name}`")) == "", None)
                .otherwise(F.col(f"`{name}`").cast("double"))
                .alias(safe)
            )
            feature_map.append({"spark_col": safe, "source_col": name})

        features_df = raw_df.select(*mapped_exprs)
        order_w = Window.orderBy(F.col("TIME_POINT"))
        bronze_df = features_df.withColumn("row_idx", (F.row_number().over(order_w) - F.lit(1)).cast("int")).select(
            "row_idx",
            "TIME_POINT",
            *safe_cols,
        )

        windows_df = spark.read.json(str(windows_jsonl))
        required = {"window_id", "start_idx", "end_idx", "split"}
        if not required.issubset(set(windows_df.columns)):
            raise ValueError(f"windows.jsonl missing required columns: {sorted(required - set(windows_df.columns))}")

        windows_selected = windows_df
        if args.split != "all":
            windows_selected = windows_selected.where(F.col("split") == F.lit(args.split))
        if args.window_id_start is not None:
            windows_selected = windows_selected.where(F.col("window_id") >= F.lit(args.window_id_start))
        if args.window_id_end is not None:
            windows_selected = windows_selected.where(F.col("window_id") <= F.lit(args.window_id_end))

        windows_selected = windows_selected.select("window_id", "start_idx", "end_idx", "split")

        start_lookup = bronze_df.select(
            F.col("row_idx").alias("_start_idx"),
            F.col("TIME_POINT").alias("start_time"),
        )
        end_lookup = bronze_df.select(
            F.col("row_idx").alias("_end_idx"),
            F.col("TIME_POINT").alias("end_time"),
        )

        silver_df = (
            windows_selected.join(start_lookup, windows_selected.start_idx == start_lookup._start_idx, "left")
            .drop("_start_idx")
            .join(end_lookup, windows_selected.end_idx == end_lookup._end_idx, "left")
            .drop("_end_idx")
            .orderBy(F.col("window_id").asc())
        )

        join_cond = (F.col("r.row_idx") >= F.col("w.start_idx")) & (F.col("r.row_idx") <= F.col("w.end_idx"))
        gold_rows_df = (
            F.broadcast(windows_selected)
            .alias("w")
            .join(bronze_df.alias("r"), join_cond, "inner")
            .select(
                F.col("w.window_id"),
                F.col("w.split"),
                F.col("w.start_idx"),
                F.col("w.end_idx"),
                F.col("r.row_idx"),
                F.col("r.TIME_POINT").alias("time_point"),
                *[F.col(f"r.{c}").alias(c) for c in safe_cols],
            )
        )

        bronze_path = output_dir / "bronze" / "features"
        silver_path = output_dir / "silver" / "windows"
        gold_path = output_dir / "gold" / "window_rows"
        bronze_path.parent.mkdir(parents=True, exist_ok=True)
        silver_path.parent.mkdir(parents=True, exist_ok=True)
        gold_path.parent.mkdir(parents=True, exist_ok=True)

        bronze_df.write.mode("overwrite").parquet(str(bronze_path))
        silver_df.write.mode("overwrite").parquet(str(silver_path))
        gold_rows_df.write.mode("overwrite").parquet(str(gold_path))

        export_dir = output_dir / "dataset-export"
        export_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(features_csv, export_dir / "features.csv")
        shutil.copy2(selected_features_file, export_dir / "selected-features.txt")
        if dataset_summary.exists():
            shutil.copy2(dataset_summary, export_dir / "dataset-summary.json")

        windows_export_lines = windows_selected.orderBy(F.col("window_id").asc()).toJSON().collect()
        with (export_dir / "windows.jsonl").open("w", encoding="utf-8") as fp:
            for line in windows_export_lines:
                fp.write(line)
                fp.write("\n")

        with (output_dir / "feature-map.json").open("w", encoding="utf-8") as fp:
            json.dump(
                {
                    "selected_feature_count": len(selected_features),
                    "mapped_feature_count": len(selected_existing),
                    "missing_feature_count": len(selected_missing),
                    "missing_features": selected_missing,
                    "feature_map": feature_map,
                },
                fp,
                ensure_ascii=False,
                indent=2,
            )
            fp.write("\n")

        row_count = bronze_df.count()
        window_count = windows_selected.count()
        gold_row_count = gold_rows_df.count()
        expected_gold_rows = (
            windows_selected.select((F.col("end_idx") - F.col("start_idx") + F.lit(1)).alias("window_size"))
            .agg(F.coalesce(F.sum("window_size"), F.lit(0)).alias("sum_rows"))
            .collect()[0]["sum_rows"]
        )
        split_counts = {r["split"]: int(r["count"]) for r in windows_selected.groupBy("split").count().collect()}

        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "dataset_dir": str(dataset_dir),
            "output_dir": str(output_dir),
            "master": args.master,
            "split_filter": args.split,
            "window_id_start": args.window_id_start,
            "window_id_end": args.window_id_end,
            "feature_count_selected": len(selected_features),
            "feature_count_mapped": len(selected_existing),
            "feature_count_missing": len(selected_missing),
            "row_count": int(row_count),
            "window_count": int(window_count),
            "split_counts": split_counts,
            "gold_row_count": int(gold_row_count),
            "gold_row_expected": int(expected_gold_rows),
            "gold_row_coverage_ratio": float(gold_row_count / expected_gold_rows) if expected_gold_rows else 0.0,
            "resource_template": {
                "driver_memory": args.driver_memory,
                "executor_memory": args.executor_memory,
                "executor_cores": args.executor_cores,
                "shuffle_partitions": args.shuffle_partitions,
            },
            "paths": {
                "bronze_features_parquet": str(bronze_path),
                "silver_windows_parquet": str(silver_path),
                "gold_window_rows_parquet": str(gold_path),
                "dataset_export": str(export_dir),
                "feature_map_json": str(output_dir / "feature-map.json"),
            },
        }

        with (output_dir / "spark-job-summary.json").open("w", encoding="utf-8") as fp:
            json.dump(summary, fp, ensure_ascii=False, indent=2)
            fp.write("\n")

        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        spark.stop()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

