# P2-01 Spark 批处理生产化 v2 首轮摘要

## 结论

- `P2-01` 已完成首轮落地，Spark 分层构建与训练触发链路可执行。
- 首轮采用 `local[*]` 模式完成端到端验证，产出 Bronze/Silver/Gold 与导出数据集。

## 本次交付

- 脚本：`source/dts-mlops/metro/scripts/run-p2-01-spark-batch-v2.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/spark/spark-job-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/pipeline-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/train/training-metrics.json`

## 关键指标

- `spark_window_count`: `3068`
- `spark_gold_row_count`: `368160`
- `gold_row_coverage_ratio`: `1.0`
- 触发训练后 `train_best_valid_loss`: `0.2990091771178603`
