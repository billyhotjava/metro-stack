# P1-04 Orchestration & Observability First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p1-04-orchestration.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930 \
  worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947`

## 关键产物

- 编排摘要：`worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/dag-run-summary.json`
- 任务指标：`worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/task-metrics.csv`
- 结构化事件日志：`worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/task-events.jsonl`
- DAG 拓扑：`worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/dag-topology.mmd`

## 结果摘要

- DAG 总状态：`success`
- 总耗时：`42.71393004700076 s`
- 任务数：`10`
- 成功任务：`10`
- 重试次数：`0`
- requestId：`req-1145694e95`
- executionId：`20260220T193947`

## 可观测性闭环说明

- 统一日志字段已生效：`requestId` / `executionId` / `modelVersion`。
- 每个任务输出：状态、耗时、attempts、日志路径，汇总在 `task-metrics.csv`。
- 失败分类规则已落地（`dependency_or_path_error`/`data_contract_error`/`registry_error`/`runtime_error`），并支持自动重试（本轮未触发）。
- 保留手工触发脚本作为应急回滚路径：`run-p1-01`/`run-p1-02`/`run-p1-03`。
