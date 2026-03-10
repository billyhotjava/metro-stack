# P0-04 无标注评估与启动链路门禁

`status`: `done`
`priority`: `P0`

## 目标

在无真值条件下建立可操作的评估和启动门禁，保证“能调、能比、能上线”。

## 范围

- 无标注 proxy 指标：告警率、稳定性、事件密度、重构误差漂移。
- 启动链路：数据校验 -> 样本构建 -> 训练 -> 评分 -> 事件输出。
- 最小测试通过标准（离线链路）。

## 子任务

1. 定义无标注场景下的参数选择目标函数。
2. 固化启动链路各步骤的输入输出契约。
3. 建立自动化 smoke 脚本与失败原因归类。
4. 输出“通过/阻塞”门禁清单。

## 验收标准

- 启动链路可自动执行并生成统一摘要报告。
- 无标注指标可稳定支持参数比较与回归。

## 风险与回滚

- 风险：proxy 指标与真实业务效果偏离。
- 回滚：引入小规模人工复核样本做校准。

## 已完成进展（2026-02-22）

- 已升级离线评分摘要追踪字段：`source/dts-mlops/metro/src/metro_mlops/scoring/offline_score_alerts.py`
  - 输出 `dataset_id/dataset_config_hash/model_run_id`
  - 输出 `severity_count`
- 已升级评分入口脚本到 v3.0.1：`source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh`
- 已补齐自动化 smoke 脚本：`services/dts-mlops/scripts/smoke-mlops-api.sh`
  - 支持直连 API 与网关 `/mlops/api` 两种模式
  - 覆盖 `health/tasks/runs/log/artifacts/cancel/stage-dry-run` 关键链路
- 已完成首轮离线评分与事件聚合，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/scoring-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/alert-events.csv`
  - `worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/window-scores.csv`
