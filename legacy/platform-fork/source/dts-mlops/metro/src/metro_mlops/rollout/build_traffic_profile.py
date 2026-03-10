#!/usr/bin/env python3
"""Build line-level traffic profile from metro .xls files for capacity planning."""

from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build real traffic profile from metro xls files")
    parser.add_argument(
        "--data-dir",
        default="/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708",
        help="Directory containing metro xls files",
    )
    parser.add_argument("--output-json", required=True, help="Path for generated traffic profile json")
    parser.add_argument("--summary-json", required=True, help="Path for summary json")
    parser.add_argument("--line-stats-csv", required=True, help="Path for per-line stats csv")
    parser.add_argument("--line-pattern", default=r"info_(?P<line>[^_]+)_.*\.xls$")
    parser.add_argument("--peak-quantile", type=float, default=0.95)
    parser.add_argument("--min-peak-multiplier", type=float, default=3.0)
    parser.add_argument("--max-peak-multiplier", type=float, default=12.0)
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--platform-overhead-month", type=float, default=700.0)
    parser.add_argument("--default-resource-tier", default="standard")
    parser.add_argument(
        "--resource-tier-map",
        default="",
        help="line:tier,line:tier; e.g. shl10:standard-plus,shl11:premium",
    )
    return parser.parse_args()


def load_xlrd():
    try:
        import xlrd  # type: ignore

        return xlrd
    except Exception as exc:  # pragma: no cover
        raise SystemExit("xlrd is required to parse .xls files") from exc


def parse_time(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S")


def is_iso_ts(value: Any) -> bool:
    return bool(ISO_TS.match(str(value).strip()))


def quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if q <= 0:
        return min(values)
    if q >= 1:
        return max(values)

    sorted_values = sorted(values)
    pos = (len(sorted_values) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    weight = pos - lo
    return float(sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight)


def parse_resource_tier_map(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not text.strip():
        return out
    for part in text.split(","):
        item = part.strip()
        if not item:
            continue
        if ":" not in item:
            continue
        key, value = item.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            out[key] = value
    return out


def main() -> int:
    args = parse_args()
    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        raise SystemExit(f"data dir not found: {data_dir}")

    output_json = Path(args.output_json)
    summary_json = Path(args.summary_json)
    line_stats_csv = Path(args.line_stats_csv)
    output_json.parent.mkdir(parents=True, exist_ok=True)

    line_pattern = re.compile(args.line_pattern)
    xls_files = sorted(glob.glob(str(data_dir / "*.xls")))
    if not xls_files:
        raise SystemExit(f"no .xls files found in {data_dir}")

    if not (0.5 <= args.peak_quantile <= 0.999):
        raise SystemExit("peak-quantile must be in [0.5, 0.999]")

    xlrd_mod = load_xlrd()
    line_times: dict[str, list[datetime]] = defaultdict(list)
    file_records: list[dict[str, Any]] = []

    for file_path in xls_files:
        file_name = Path(file_path).name
        match = line_pattern.match(file_name)
        if not match:
            continue
        line_id = match.group("line") if "line" in match.groupdict() else "unknown"

        wb = xlrd_mod.open_workbook(file_path, on_demand=True)
        if "general" not in wb.sheet_names():
            continue
        sh = wb.sheet_by_name("general")
        if sh.nrows == 0:
            continue

        valid_points = 0
        t_min: datetime | None = None
        t_max: datetime | None = None
        for r in range(1, sh.nrows):
            raw = str(sh.cell_value(r, 0)).strip()
            if not is_iso_ts(raw):
                continue
            ts = parse_time(raw)
            line_times[line_id].append(ts)
            valid_points += 1
            if t_min is None or ts < t_min:
                t_min = ts
            if t_max is None or ts > t_max:
                t_max = ts

        file_records.append(
            {
                "file": file_name,
                "line_id": line_id,
                "rows": sh.nrows,
                "valid_time_points": valid_points,
                "time_min": t_min.strftime("%Y-%m-%dT%H:%M:%S") if t_min else "",
                "time_max": t_max.strftime("%Y-%m-%dT%H:%M:%S") if t_max else "",
            }
        )

    if not line_times:
        raise SystemExit("no valid line time points found")

    tier_map = parse_resource_tier_map(args.resource_tier_map)
    lines_out: list[dict[str, Any]] = []

    with line_stats_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "line_id",
                "sample_count",
                "active_seconds",
                "covered_seconds",
                "base_wps",
                "p95_wps",
                "p99_wps",
                "max_wps",
                "recommended_peak_multiplier",
            ]
        )

        for line_id in sorted(line_times.keys()):
            timestamps = sorted(line_times[line_id])
            second_counts = Counter(ts.replace(microsecond=0) for ts in timestamps)
            minute_counts = Counter(ts.replace(second=0, microsecond=0) for ts in timestamps)

            sample_count = len(timestamps)
            active_seconds = len(second_counts)
            covered_seconds = int((timestamps[-1] - timestamps[0]).total_seconds()) + 1
            base_wps = float(sample_count) / max(active_seconds, 1)
            minute_wps_values = [count / 60.0 for count in minute_counts.values()]

            p95_wps = quantile(minute_wps_values, 0.95)
            p99_wps = quantile(minute_wps_values, 0.99)
            peak_wps = quantile(minute_wps_values, args.peak_quantile)
            max_wps = max(minute_wps_values) if minute_wps_values else 0.0

            raw_multiplier = peak_wps / max(base_wps, 1e-9)
            recommended_peak_multiplier = min(
                args.max_peak_multiplier,
                max(args.min_peak_multiplier, raw_multiplier),
            )

            writer.writerow(
                [
                    line_id,
                    sample_count,
                    active_seconds,
                    covered_seconds,
                    round(base_wps, 6),
                    round(p95_wps, 6),
                    round(p99_wps, 6),
                    round(max_wps, 6),
                    round(recommended_peak_multiplier, 6),
                ]
            )

            lines_out.append(
                {
                    "line_id": line_id,
                    "line_name": f"metro-{line_id}",
                    "base_wps": round(base_wps, 6),
                    "peak_multiplier": round(recommended_peak_multiplier, 6),
                    "resource_tier": tier_map.get(line_id, args.default_resource_tier),
                    "dataset_dir": str(data_dir),
                    "stats": {
                        "sample_count": sample_count,
                        "active_seconds": active_seconds,
                        "covered_seconds": covered_seconds,
                        "p95_wps": round(p95_wps, 6),
                        "p99_wps": round(p99_wps, 6),
                        "max_wps": round(max_wps, 6),
                        "peak_quantile_wps": round(peak_wps, 6),
                        "peak_quantile": args.peak_quantile,
                    },
                }
            )

    profile = {
        "profile_name": f"metro-real-traffic-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "generated_at": now_utc(),
        "source_data_dir": str(data_dir),
        "currency": args.currency,
        "platform_overhead_month": args.platform_overhead_month,
        "metric_definition": {
            "base_wps": "mean sample count per active second from general.TIME_POINT",
            "peak_multiplier": "clamped(peak_quantile_wps/base_wps)",
            "peak_quantile": args.peak_quantile,
            "min_peak_multiplier": args.min_peak_multiplier,
            "max_peak_multiplier": args.max_peak_multiplier,
        },
        "lines": lines_out,
    }

    summary = {
        "generated_at": now_utc(),
        "source_data_dir": str(data_dir),
        "file_count": len(file_records),
        "line_count": len(lines_out),
        "line_ids": [x["line_id"] for x in lines_out],
        "output_json": str(output_json),
        "line_stats_csv": str(line_stats_csv),
        "files": file_records,
    }

    with output_json.open("w", encoding="utf-8") as fp:
        json.dump(profile, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    with summary_json.open("w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    print(json.dumps({"summary": summary, "profile": profile}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
