# P0-04 Offline Scoring & Alert First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930 \
  worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538`

## 输出产物

- 窗口评分：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/window-scores.csv`
- 事件表（CSV）：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/alert-events.csv`
- 事件表（JSONL）：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/alert-events.jsonl`
- 摘要：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/scoring-summary.json`
- 运行日志：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/run.log`

## 结果摘要

- 评分切分：`valid`
- 窗口总数：`614`
- 告警窗口：`11`
- 聚合事件数：`2`
- 阈值：`3.0262163174152383`
- 阈值版本：`static_quantile_q995_from_training`
- 事件聚合参数：`min_event_windows=2, max_gap_windows=1`

事件示例：

- 事件 1：`2025-07-08T14:26:04` ~ `2025-07-08T14:29:23`，`window_count=5`，`severity=low`
- 事件 2：`2025-07-08T16:48:24` ~ `2025-07-08T16:52:03`，`window_count=6`，`severity=high`

## 观察

- 告警窗口聚合后得到 2 个可运维消费的异常事件，满足 P0 基线闭环要求。
- 第二个事件峰值明显更高（`max_score=7.568421364`），可优先用于误报审计和阈值策略迭代。
