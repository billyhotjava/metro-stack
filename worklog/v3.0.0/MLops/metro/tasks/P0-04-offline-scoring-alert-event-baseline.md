# P0-04 离线评分与告警事件基线

`status`: `done`
`priority`: `P0`

## 目标

把模型分数转成“可运维消费”的异常事件清单。

## 范围

- 输入：训练好的模型、离线待评分数据
- 输出：异常分数明细、事件表、简版处置建议

## 子任务

1. 实现批量评分脚本（按窗口输出 score）。
2. 实现阈值策略 baseline（静态分位数阈值）。
3. 实现事件聚合（开始/结束/持续时长/严重度）。
4. 设计异常事件表结构并落地存储。

## 验收标准

- 评分任务可稳定产出事件清单。
- 事件记录包含追溯字段（模型版本、数据区间、阈值版本）。

## 风险与回滚

- 风险：告警抖动导致误报洪峰。
- 回滚：加入最小持续时长与窗口平滑策略。

## 已完成进展（2026-02-20）

- 已落地离线评分与事件聚合脚本：`source/dts-mlops/metro/src/metro_mlops/scoring/offline_score_alerts.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh`。
- 已完成首轮离线评分与事件聚合：
  - `worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/scoring-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/window-scores.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/alert-events.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p0-04/20260220T190538/alert-events.jsonl`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p0-04-scoring-alert-first-pass.md`。
