# P0-03 LSTM-AE 工业基线 v2 首轮落地摘要

## 结论

- `P0-03` 已完成首轮训练闭环，模型产物可直接进入离线评分链路。
- 训练过程中 `train/valid loss` 稳定下降，无异常中断。

## 本次交付

- 训练脚本升级：`source/dts-mlops/metro/src/metro_mlops/training/train_lstm_ae.py`
- 训练入口脚本升级：`source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/model.pt`
- `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/scaler.json`
- `worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/training-metrics.json`

## 关键指标

- `best_valid_loss`: `0.29559892755766254`
- `threshold(q=0.995)`: `3.0262163174152383`
- `feature_count`: `145`
- `train_windows/valid_windows`: `2454/614`
- `valid_alert_count`: `11`

## 对后续任务影响

- `P0-04` 可直接加载当前 `model.pt + scaler.json` 进入离线评分与事件聚合。
