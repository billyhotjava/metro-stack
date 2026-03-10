# P2-01 Spark 批处理特征与训练生产化 v2

`status`: `done`
`priority`: `P2`

## 目标

将离线样本构建和训练输入处理迁移到 Spark 生产流程。

## 范围

- Bronze/Silver/Gold 分层数据集产出。
- 与离线脚本同口径特征计算与窗口构建。
- 批量训练输入导出与审计日志。

## 子任务

1. 固化 Spark 作业参数与运行模板。
2. 校验 Spark 与本地离线结果一致性。
3. 增加失败重试与断点恢复机制。
4. 输出批处理作业运行摘要。

## 验收标准

- Spark 结果与离线口径偏差在可接受范围。
- 具备可重复执行和失败恢复能力。

## 风险与回滚

- 风险：分布式计算口径偏差影响模型效果。
- 回滚：关键环节保留本地脚本兜底模式。

## 已完成进展（2026-02-22）

- 已新增 v3.0.1 Spark 批处理入口：`source/dts-mlops/metro/scripts/run-p2-01-spark-batch-v2.sh`
- 已完成首轮 Spark 分层构建 + 触发训练，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/spark/spark-job-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/pipeline-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/train/training-metrics.json`
