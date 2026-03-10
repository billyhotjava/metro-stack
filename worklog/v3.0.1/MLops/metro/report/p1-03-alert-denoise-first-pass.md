# P1-03 告警去抖与事件聚合 v2 首轮落地摘要

## 结论

- `P1-03` 已完成首轮落地，新增事件去抖与聚合二次处理能力。
- 当前策略下事件从源输入 `1` 条保持为 `1` 条，未触发限流抑制。

## 本次交付

- 模块：`source/dts-mlops/metro/src/metro_mlops/scoring/alert_denoise_v2.py`
- 脚本：`source/dts-mlops/metro/scripts/run-p1-03-alert-denoise.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p1-03/20260222T165416/denoise-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p1-03/20260222T165416/denoised-events.csv`

## 关键指标

- `source_event_count`: `1`
- `merged_event_count`: `1`
- `final_event_count`: `1`
- `suppressed_by_rate_limit`: `0`
