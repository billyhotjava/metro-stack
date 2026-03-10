# P3-05 No-label Auto Tuning First Pass (2026-02-21)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-05-no-label-tuning.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802`

## 关键产物

- 调参摘要：`worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/tuning-summary.json`
- 候选结果：`worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/candidate-results.csv`
- 最佳配置：`worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/best-config.json`
- 应用脚本：`worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/apply-best-config.sh`

## 结果摘要

- 候选组合：`45`
- 目标：
  - `target_alert_ratio=0.02`
  - `target_events_per_hour=0.5`
- 推荐参数：
  - `threshold_quantile=0.99`
  - `threshold=2.827840869`
  - `min_event_windows=2`
  - `max_gap_windows=0`
- 推荐参数下统计：
  - `alert_window_count=11/614`
  - `event_count=2`
  - `events_per_hour=0.5873`

## 观察

- 当前样本事件形态较稳定，`min_event_windows/max_gap_windows` 对结果影响较小，主要由阈值决定。
- 建议把 `apply-best-config.sh` 作为默认回放入口，并在新增数据后周期性重跑 `P3-05`。
