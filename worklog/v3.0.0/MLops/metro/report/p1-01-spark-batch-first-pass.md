# P1-01 Spark Batch Training Pipeline First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p1-01-spark-batch-training.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930
```

默认参数：

- `MASTER=local[*]`
- `SPLIT=all`
- `TRIGGER_TRAIN=1`
- `TRAIN_EPOCHS=1`

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704`

## Spark 分层产物

- Bronze 特征层：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/bronze/features`
- Silver 窗口层：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/silver/windows`
- Gold 窗口行层：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/gold/window_rows`
- 数据集导出：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/dataset-export`
- 特征映射：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/feature-map.json`
- Spark 摘要：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/spark/spark-job-summary.json`

## 训练触发与回收产物

- 训练指标：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/train/training-metrics.json`
- 模型参数：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/train/model.pt`
- 归一化工件：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/train/scaler.json`
- 管道摘要：`worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/pipeline-summary.json`

## 结果摘要

- 样本行数（Spark Bronze）：`61475`
- 窗口数（Spark Silver）：`3068`（`train=2454`, `valid=614`）
- Gold 行数：`368160`
- Gold 覆盖率：`1.0`
- 训练（1 epoch）最优验证损失：`0.2990091771178603`
- 阈值：`3.0296532189846053`

## 观察

- P1-01 首轮已完成“Spark 样本构建 + 训练触发 + 产物回收”闭环。
- 当前日志存在 `WindowExec: No Partition Defined` 告警，后续在大规模集群场景需优化全局排序策略以降低单分区压力。
