# P1-01 Spark 批处理训练管道

`status`: `done`
`priority`: `P1`

## 目标

将训练样本构建与离线训练作业迁移到 Spark 批处理链路，支撑规模化。

## 范围

- 样本构建：Spark SQL / PySpark
- 存储：训练特征与中间数据分层落地
- 编排：接入现有调度体系

## 子任务

1. 设计 Spark 作业输入输出契约。
2. 落地样本构建 Spark Job（含增量策略）。
3. 落地训练触发与产物回收流程。
4. 建立资源参数模板（driver/executor/并发）。

## 验收标准

- 样本构建可在 Spark 环境稳定完成。
- 与 P0 离线结果在可接受偏差内一致。

## 风险与回滚

- 风险：资源配置不当导致作业不稳定。
- 回滚：保留单机基线链路作为兜底执行路径。

## 已完成进展（2026-02-20）

- 已落地 Spark 样本构建与分层脚本：`source/dts-mlops/metro/src/metro_mlops/spark/build_training_layers.py`。
- 已落地一键管道入口（含训练触发与产物回收）：`source/dts-mlops/metro/scripts/run-p1-01-spark-batch-training.sh`。
- 已完成首轮本地 Spark 验证（`local[*]`）：
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/spark-job-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/feature-map.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/bronze/features`
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/silver/windows`
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/gold/window_rows`
- 已完成训练触发与回收验证：
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/train/training-metrics.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/pipeline-summary.json`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p1-01-spark-batch-first-pass.md`。
