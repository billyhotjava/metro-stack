# P1-04 LSTM 家族基线对比

`status`: `done`
`priority`: `P1`

## 目标

在不脱离 LSTM 路线前提下，选出更适合当前数据的模型结构。

## 范围

- 对比候选：LSTM-AE、Stacked LSTM-AE、BiLSTM-AE。
- 统一训练预算、统一评估切片、统一阈值流程。
- 输出推荐模型及不推荐原因。

## 子任务

1. 固化模型对比实验配置矩阵。
2. 执行同口径实验并收集指标。
3. 输出模型表现、资源开销与稳定性对比。
4. 形成默认模型选型决议。

## 验收标准

- 生成可审计的模型对比报告。
- 明确 v3.0.1 默认结构并完成配置冻结。

## 风险与回滚

- 风险：模型差异不显著导致决策不稳定。
- 回滚：维持当前 LSTM-AE 基线并继续积累样本。

## 已完成进展（2026-02-22）

- 已扩展模型支持 BiLSTM 编码：`source/dts-mlops/metro/src/metro_mlops/models/lstm_autoencoder.py`
- 已新增家族对比模块：`source/dts-mlops/metro/src/metro_mlops/training/compare_lstm_family.py`
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p1-04-lstm-family-compare.sh`
- 已完成首轮三候选对比，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/family-comparison.csv`
  - `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/family-comparison-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/apply-best-family-config.sh`
