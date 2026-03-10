# P0-04 离线评分与无标注门禁首轮摘要

## 结论

- `P0-04` 已完成首轮闭环，离线评分与事件聚合可复现执行。
- 当前基线在 `valid` 切片上产出 `11` 个告警窗口、`2` 个聚合事件。

## 本次交付

- 评分脚本升级：`source/dts-mlops/metro/src/metro_mlops/scoring/offline_score_alerts.py`
- 执行脚本升级：`source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/scoring-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/window-scores.csv`
- `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/alert-events.csv`

## 关键指标

- `split`: `valid`
- `window_count`: `614`
- `alert_window_count`: `11`
- `event_count`: `2`
- `threshold`: `3.0262163174152383`
- `severity_count`: `low=1, medium=0, high=1`

## 启动链路门禁结论（首轮）

- 数据契约校验：通过
- 样本构建：通过
- 训练产物生成：通过
- 离线评分与事件聚合：通过
- 追溯链路（dataset_id/model_run_id）：通过
