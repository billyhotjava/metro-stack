# P3-06 Rolling No-label Tuning First Pass (2026-02-21)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-06-rolling-no-label-tuning.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240`

## 关键产物

- 滚动摘要：`worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/rolling-tuning-summary.json`
- 聚合候选：`worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/aggregate-candidates.csv`
- 逐运行候选：`worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/per-run-candidates.csv`
- 稳定推荐：`worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/rolling-best-config.json`
- 应用脚本：`worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/apply-stable-config.sh`

## 结果摘要

- 参与聚合运行数：`3`
- 回看窗口：`10`（实际命中 3 次）
- 目标：
  - `target_alert_ratio=0.02`
  - `target_events_per_hour=0.5`
- 稳定推荐参数：
  - `threshold_quantile=0.99`
  - `threshold=2.827840869`
  - `min_event_windows=2`
  - `max_gap_windows=0`
  - `stable_objective_score=0.3511`

## 观察

- 3 次运行结果一致性高（`std_objective_score=0`），当前参数稳定。
- 当新增更多评分运行后，建议保持 `P3-06` 周期执行以持续校准稳定参数。
