# P0-03 LSTM-AE 离线训练与评估基线

`status`: `done`
`priority`: `P0`

## 目标

建立首个可复现的 LSTM-AE 训练与评估流程，输出模型基线。

## 范围

- 模型：LSTM Encoder-Decoder AutoEncoder
- 训练框架：PyTorch（首版）
- 评估指标：重构误差分布、PR 曲线（如有标签）、误报样本审计

## 子任务

1. 定义模型结构与超参数模板。
2. 实现训练脚本（含早停、checkpoint、随机种子固化）。
3. 实现离线评估脚本（误差分布与阈值建议）。
4. 产出基线模型包（weights + config + metrics + commit id）。

## 验收标准

- 完成一次端到端训练并生成可加载模型。
- 评估报告可追溯到数据版本与代码版本。

## 风险与回滚

- 风险：训练不稳定或收敛慢。
- 回滚：保留小模型 baseline 并限制训练轮次保障可用性。

## 已完成进展（2026-02-20）

- 已落地模型定义：`source/dts-mlops/metro/src/metro_mlops/models/lstm_autoencoder.py`。
- 已落地训练评估脚本：`source/dts-mlops/metro/src/metro_mlops/training/train_lstm_ae.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`。
- 已完成首轮 8 epoch 基线训练：
  - `worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/training-metrics.json`
  - `worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/model.pt`
  - `worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402/scaler.json`
- 已完成修复后快速回归验证（1 epoch）：
  - `worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T190043/training-metrics.json`
- 已补充首轮训练摘要：`worklog/v3.0.0/MLops/metro/report/p0-03-training-first-pass.md`。
