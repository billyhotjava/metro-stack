# P0-03 LSTM-AE 工业基线 v2

`status`: `done`
`priority`: `P0`

## 目标

形成稳定可复现的 LSTM-AE 工业基线模型，明确默认超参数与训练范式。

## 范围

- LSTM Encoder-Decoder AutoEncoder（可选多层/BiLSTM）。
- 训练稳定性：随机种子、早停、梯度裁剪、异常 batch 防护。
- 产物规范：`model + scaler + config + metrics + commit id`。

## 子任务

1. 固化模型结构模板与参数配置层。
2. 增加训练稳定性策略与日志指标。
3. 输出重构误差分布与分位统计。
4. 形成可重复基线训练命令与产物目录规范。

## 验收标准

- 连续多次训练关键指标波动在可控范围内。
- 模型产物可被评分链路直接加载。

## 风险与回滚

- 风险：模型过拟合正常窗口，泛化不足。
- 回滚：使用更浅层网络和更强正则作为保底配置。

## 已完成进展（2026-02-22）

- 已增强训练稳态能力：`source/dts-mlops/metro/src/metro_mlops/training/train_lstm_ae.py`
  - 新增 `grad_clip` 梯度裁剪
  - 新增非有限 loss 防护
  - 新增 `dataset_id/config_hash` 贯通到训练指标
- 已升级一键脚本到 v3.0.1：`source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`
- 已完成首轮 8 epoch 训练，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/training-metrics.json`
  - `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/model.pt`
  - `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/scaler.json`
