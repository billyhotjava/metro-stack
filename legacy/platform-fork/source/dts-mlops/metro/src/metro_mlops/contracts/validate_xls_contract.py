#!/usr/bin/env python3
"""Validate metro signal xls files against P0-01 data contract."""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
CONTRACT_VERSION = "2.0.0"

QUALITY_POLICY = {
    "completeness": {"pass": 95.0, "warn": 90.0},
    "consistency": {"pass": 92.0, "warn": 85.0},
    "stability": {"pass": 90.0, "warn": 80.0},
    "overall": {"pass": 93.0, "warn": 85.0},
}


@dataclass
class FileSummary:
    file: str
    size_mb: float
    sheets: list[str]
    errors: list[str]
    warnings: list[str]
    general_rows: int = 0
    general_cols: int = 0
    general_features: int = 0
    general_feature_names: list[str] | None = None
    general_time_points: int = 0
    general_time_min: str | None = None
    general_time_max: str | None = None
    general_time_duplicates: int = 0
    general_time_disorder: int = 0
    general_prefix_top: list[tuple[str, int]] | None = None
    traffic_rows: int = 0
    traffic_cols: int = 0
    traffic_time_points: int = 0
    traffic_time_min: str | None = None
    traffic_time_max: str | None = None
    traffic_time_duplicates: int = 0
    traffic_time_disorder: int = 0


def is_iso_ts(value: Any) -> bool:
    return bool(ISO_TS.match(str(value).strip()))


def parse_iso_ts(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S")


def load_xlrd():
    try:
        import xlrd  # type: ignore

        return xlrd
    except Exception as exc:  # pragma: no cover
        print(
            "ERROR: xlrd is required to parse .xls files. "
            "Run scripts/run-p0-01-baseline.sh or install xlrd in your environment.",
            file=sys.stderr,
        )
        raise SystemExit(2) from exc


def collect_sheet_times(sheet, start_row: int) -> dict[str, Any]:
    times: list[str] = []
    seen = set()
    duplicate_count = 0
    disorder_count = 0
    prev_ts: datetime | None = None

    for row_idx in range(start_row, sheet.nrows):
        value = str(sheet.cell_value(row_idx, 0)).strip()
        if not is_iso_ts(value):
            continue
        current_ts = parse_iso_ts(value)
        times.append(value)
        if value in seen:
            duplicate_count += 1
        else:
            seen.add(value)
        if prev_ts is not None and current_ts < prev_ts:
            disorder_count += 1
        prev_ts = current_ts

    return {
        "times": times,
        "duplicates": duplicate_count,
        "disorder": disorder_count,
    }


def summarize_file(path: str, xlrd_mod) -> FileSummary:
    wb = xlrd_mod.open_workbook(path, on_demand=True)
    sheets = wb.sheet_names()
    summary = FileSummary(
        file=os.path.basename(path),
        size_mb=round(os.path.getsize(path) / 1024.0 / 1024.0, 2),
        sheets=sheets,
        errors=[],
        warnings=[],
        general_feature_names=[],
    )

    required_sheets = {"general", "traffic_source"}
    missing = required_sheets.difference(set(sheets))
    if missing:
        summary.errors.append(f"missing_sheets={sorted(missing)}")
        return summary

    # general
    general = wb.sheet_by_name("general")
    summary.general_rows = general.nrows
    summary.general_cols = general.ncols
    summary.general_features = max(general.ncols - 1, 0)

    if general.nrows == 0:
        summary.errors.append("general_empty")
    else:
        first_col = str(general.cell_value(0, 0)).strip()
        if first_col != "TIME_POINT":
            summary.errors.append(f"general_col0_expected_TIME_POINT_actual={first_col}")

    feature_names: list[str] = []
    if general.nrows > 0:
        for col_idx in range(1, general.ncols):
            header = str(general.cell_value(0, col_idx)).strip()
            if header:
                feature_names.append(header)
    summary.general_feature_names = feature_names

    general_times = collect_sheet_times(general, start_row=1)
    summary.general_time_points = len(general_times["times"])
    summary.general_time_duplicates = general_times["duplicates"]
    summary.general_time_disorder = general_times["disorder"]

    if summary.general_time_duplicates > 0:
        summary.warnings.append(f"general_time_duplicates={summary.general_time_duplicates}")
    if summary.general_time_disorder > 0:
        summary.warnings.append(f"general_time_disorder={summary.general_time_disorder}")

    if general_times["times"]:
        summary.general_time_min = min(general_times["times"])
        summary.general_time_max = max(general_times["times"])
    else:
        summary.errors.append("general_no_iso_timestamp")

    prefixes = Counter()
    for header in feature_names:
        prefixes[header.split(":", 1)[0]] += 1
    summary.general_prefix_top = prefixes.most_common(8)

    # traffic_source
    traffic = wb.sheet_by_name("traffic_source")
    summary.traffic_rows = traffic.nrows
    summary.traffic_cols = traffic.ncols
    if traffic.ncols != 256:
        summary.warnings.append(f"traffic_cols_expected_256_actual={traffic.ncols}")

    traffic_times = collect_sheet_times(traffic, start_row=0)
    summary.traffic_time_points = len(traffic_times["times"])
    summary.traffic_time_duplicates = traffic_times["duplicates"]
    summary.traffic_time_disorder = traffic_times["disorder"]

    if summary.traffic_time_duplicates > 0:
        summary.warnings.append(f"traffic_time_duplicates={summary.traffic_time_duplicates}")
    if summary.traffic_time_disorder > 0:
        summary.warnings.append(f"traffic_time_disorder={summary.traffic_time_disorder}")

    if traffic_times["times"]:
        summary.traffic_time_min = min(traffic_times["times"])
        summary.traffic_time_max = max(traffic_times["times"])
    else:
        summary.errors.append("traffic_no_iso_timestamp")

    return summary


def evaluate_level(score: float, metric_name: str) -> str:
    policy = QUALITY_POLICY[metric_name]
    if score >= policy["pass"]:
        return "pass"
    if score >= policy["warn"]:
        return "warn"
    return "fail"


def compute_quality_scores(
    summaries: list[FileSummary], feature_union: list[str]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    union_count = max(len(feature_union), 1)
    per_file: list[dict[str, Any]] = []

    completeness_total = 0.0
    consistency_total = 0.0
    stability_total = 0.0
    overall_total = 0.0

    for item in summaries:
        required_sheets_present = 2 - len([e for e in item.errors if e.startswith("missing_sheets=")])
        sheet_ratio = max(min(required_sheets_present / 2.0, 1.0), 0.0)
        general_expected = max(item.general_rows - 1, 1)
        traffic_expected = max(item.traffic_rows, 1)
        general_time_ratio = min(item.general_time_points / general_expected, 1.0)
        traffic_time_ratio = min(item.traffic_time_points / traffic_expected, 1.0)
        feature_density_ratio = min(item.general_features / 80.0, 1.0)
        completeness = (
            sheet_ratio * 0.35
            + general_time_ratio * 0.35
            + traffic_time_ratio * 0.2
            + feature_density_ratio * 0.1
        ) * 100.0

        consistency = 100.0
        has_col0_error = any(e.startswith("general_col0_expected_TIME_POINT") for e in item.errors)
        if has_col0_error:
            consistency -= 30.0
        if item.traffic_cols != 256:
            consistency -= 20.0
        consistency -= min((item.general_time_duplicates + item.traffic_time_duplicates) * 0.5, 15.0)
        consistency -= min((item.general_time_disorder + item.traffic_time_disorder) * 8.0, 40.0)
        consistency = max(consistency, 0.0)

        feature_coverage = min(item.general_features / union_count, 1.0)
        sequence_quality = max(
            0.0,
            1.0 - min((item.general_time_disorder + item.traffic_time_disorder) / 5.0, 1.0),
        )
        stability = (feature_coverage * 0.7 + sequence_quality * 0.3) * 100.0

        overall = completeness * 0.45 + consistency * 0.35 + stability * 0.2

        completeness = round(completeness, 2)
        consistency = round(consistency, 2)
        stability = round(stability, 2)
        overall = round(overall, 2)

        completeness_total += completeness
        consistency_total += consistency
        stability_total += stability
        overall_total += overall

        per_file.append(
            {
                "file": item.file,
                "completeness": {
                    "score": completeness,
                    "level": evaluate_level(completeness, "completeness"),
                },
                "consistency": {
                    "score": consistency,
                    "level": evaluate_level(consistency, "consistency"),
                },
                "stability": {
                    "score": stability,
                    "level": evaluate_level(stability, "stability"),
                    "feature_coverage_ratio": round(feature_coverage, 4),
                },
                "overall": {"score": overall, "level": evaluate_level(overall, "overall")},
                "blocking_errors": item.errors,
                "quality_warnings": item.warnings,
            }
        )

    if not per_file:
        return [], {
            "averages": {
                "completeness": 0.0,
                "consistency": 0.0,
                "stability": 0.0,
                "overall": 0.0,
            },
            "overall_level": "fail",
            "policy": QUALITY_POLICY,
        }

    file_count = len(per_file)
    avg_completeness = round(completeness_total / file_count, 2)
    avg_consistency = round(consistency_total / file_count, 2)
    avg_stability = round(stability_total / file_count, 2)
    avg_overall = round(overall_total / file_count, 2)

    return per_file, {
        "averages": {
            "completeness": avg_completeness,
            "consistency": avg_consistency,
            "stability": avg_stability,
            "overall": avg_overall,
        },
        "overall_level": evaluate_level(avg_overall, "overall"),
        "policy": QUALITY_POLICY,
    }


def build_field_mapping(summaries: list[FileSummary]) -> dict[str, Any]:
    files = [item.file for item in summaries]
    feature_union = sorted({name for item in summaries for name in (item.general_feature_names or [])})
    feature_presence = []
    prefix_distribution = Counter()

    for feature in feature_union:
        present_files = sorted(
            [item.file for item in summaries if feature in set(item.general_feature_names or [])]
        )
        prefix_distribution[feature.split(":", 1)[0]] += 1
        feature_presence.append(
            {
                "feature": feature,
                "present_file_count": len(present_files),
                "coverage_ratio": round(len(present_files) / max(len(summaries), 1), 4),
                "present_files": present_files,
            }
        )

    missing_by_file = []
    feature_set = set(feature_union)
    for item in summaries:
        current = set(item.general_feature_names or [])
        missing = sorted(feature_set.difference(current))
        missing_by_file.append(
            {
                "file": item.file,
                "missing_feature_count": len(missing),
                "missing_features_top20": missing[:20],
            }
        )

    return {
        "contract_version": CONTRACT_VERSION,
        "file_count": len(files),
        "files": files,
        "general": {
            "time_column": "TIME_POINT",
            "feature_count_union": len(feature_union),
            "canonical_features": feature_union,
            "prefix_distribution": [
                {"prefix": prefix, "feature_count": cnt} for prefix, cnt in prefix_distribution.most_common()
            ],
            "feature_presence": feature_presence,
            "missing_features_by_file": missing_by_file,
        },
        "traffic_source": {
            "time_column_index": 0,
            "expected_column_count": 256,
            "observed_column_count_set": sorted({item.traffic_cols for item in summaries}),
        },
    }


def build_contract_schema() -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:metro:mlops:contracts:metro-xls-contract-v2",
        "title": "Metro Signal XLS Data Contract V2",
        "type": "object",
        "required": ["contract_version", "workbook", "quality_gate"],
        "properties": {
            "contract_version": {"type": "string", "const": CONTRACT_VERSION},
            "workbook": {
                "type": "object",
                "required": ["required_sheets", "general", "traffic_source"],
                "properties": {
                    "required_sheets": {
                        "type": "array",
                        "items": {"type": "string"},
                        "const": ["general", "traffic_source"],
                    },
                    "general": {
                        "type": "object",
                        "required": ["time_column", "timestamp_format", "feature_column_min"],
                        "properties": {
                            "time_column": {"type": "string", "const": "TIME_POINT"},
                            "timestamp_format": {
                                "type": "string",
                                "const": "YYYY-MM-DDTHH:mm:ss",
                            },
                            "feature_column_min": {"type": "integer", "minimum": 1},
                        },
                    },
                    "traffic_source": {
                        "type": "object",
                        "required": ["time_column_index", "column_count_expected"],
                        "properties": {
                            "time_column_index": {"type": "integer", "const": 0},
                            "column_count_expected": {"type": "integer", "const": 256},
                            "timestamp_format": {
                                "type": "string",
                                "const": "YYYY-MM-DDTHH:mm:ss",
                            },
                        },
                    },
                },
            },
            "quality_gate": {
                "type": "object",
                "required": ["completeness", "consistency", "stability", "overall"],
                "properties": {
                    "completeness": {"type": "object"},
                    "consistency": {"type": "object"},
                    "stability": {"type": "object"},
                    "overall": {"type": "object"},
                },
            },
        },
    }


def run(data_dir: str) -> dict[str, Any]:
    xlrd_mod = load_xlrd()
    files = sorted(glob.glob(os.path.join(data_dir, "*.xls")))
    if not files:
        raise SystemExit(f"No .xls files found in {data_dir}")

    summaries = [summarize_file(path, xlrd_mod) for path in files]
    error_count = sum(len(item.errors) for item in summaries)
    warning_count = sum(len(item.warnings) for item in summaries)

    field_mapping = build_field_mapping(summaries)
    quality_files, quality_summary = compute_quality_scores(
        summaries, field_mapping["general"]["canonical_features"]
    )
    overall_ok = error_count == 0 and quality_summary["overall_level"] != "fail"

    return {
        "contract_version": CONTRACT_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_dir": data_dir,
        "file_count": len(summaries),
        "error_count": error_count,
        "warning_count": warning_count,
        "ok": overall_ok,
        "files": [asdict(item) for item in summaries],
        "field_mapping": field_mapping,
        "quality": {
            "policy": QUALITY_POLICY,
            "files": quality_files,
            "summary": quality_summary,
        },
        "contract_schema": build_contract_schema(),
    }


def write_json(path: str, payload: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate metro xls data contract")
    parser.add_argument(
        "--data-dir",
        default="/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708",
        help="Directory containing xls files",
    )
    parser.add_argument("--json-out", default="", help="Write JSON summary to file")
    parser.add_argument("--field-map-out", default="", help="Write field mapping summary to file")
    parser.add_argument("--schema-out", default="", help="Write contract JSON schema to file")
    args = parser.parse_args()

    result = run(args.data_dir)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)

    if args.json_out:
        write_json(args.json_out, result)
    if args.field_map_out:
        write_json(args.field_map_out, result["field_mapping"])
    if args.schema_out:
        write_json(
            args.schema_out,
            {
                "contract_version": result["contract_version"],
                "quality_policy": QUALITY_POLICY,
                "schema": result["contract_schema"],
            },
        )

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
