# P1-04 Airflow 编排与可观测闭环

`status`: `done`
`priority`: `P1`

## 目标

将训练、评估、发布、评分回灌纳入统一编排，并补齐链路可观测。

## 范围

- DAG：训练 DAG、评分 DAG、回灌 DAG
- 可观测：任务状态、耗时、失败分类、重试策略
- 审计：关键操作审计

## 子任务

1. 设计并实现端到端 DAG 拓扑。
2. 统一任务日志结构（requestId/executionId/modelVersion）。
3. 增加失败分类与自动重试策略。
4. 产出标准化运行看板指标。

## 验收标准

- 端到端 DAG 可一键触发并可视化追踪。
- 失败任务具备可读错误和可执行恢复建议。

## 风险与回滚

- 风险：编排复杂度上升导致排障困难。
- 回滚：保留关键节点手工触发方案作为应急路径。

## 已完成进展（2026-02-20）

- 已落地端到端编排执行器：`source/dts-mlops/metro/src/metro_mlops/orchestration/run_p1_pipeline.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p1-04-orchestration.sh`。
- 已落地 Airflow DAG 模板：`services/mlops/metro/third_party/airflow/dags/metro_mlops_p1_pipeline_dag.py`。
- 已完成首轮编排闭环验证：
  - `worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/dag-run-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/task-metrics.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/task-events.jsonl`
  - `worklog/v3.0.0/MLops/metro/raw/p1-04/20260220T193947/dag-topology.mmd`
- 已实现统一日志字段：`requestId` / `executionId` / `modelVersion`。
- 已实现失败分类与自动重试框架（本轮 `retryCount=0`）。
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p1-04-orchestration-observability-first-pass.md`。
