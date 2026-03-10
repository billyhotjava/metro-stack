# P0-03 LSTM-AE Training First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh
```

输入数据集目录（自动选择最新）：

- `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930`

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402`

## 输出产物

- 模型参数：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/model.pt`
- 归一化工件：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/scaler.json`
- 训练指标：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/training-metrics.json`
- 训练分数：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/train-scores.csv`
- 验证分数：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/valid-scores.csv`
- 运行日志：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/run.log`

## 结果摘要

- 设备：`cpu`
- 特征维度：`145`
- 训练窗口：`2454`
- 验证窗口：`614`
- 训练轮次：`8`
- 最优验证损失：`0.29559892755766254`
- 阈值策略：`train score 99.5% quantile`
- 阈值：`3.0262163174152383`
- 验证集告警窗口：`11 / 614`

## 观察

- 损失收敛平稳，8 轮内持续小幅下降，无抖动或发散。
- 当前阈值策略可作为 `P0-04` 离线评分告警基线输入。

## 回归验证

为修复训练时间戳的 UTC 弃用告警，完成 1 轮快速回归：

- 命令：`EPOCHS=1 bash source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`
- 产物：`worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T190043/training-metrics.json`
- 结果：脚本可正常运行，时间戳告警已消除。
