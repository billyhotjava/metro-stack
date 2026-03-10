# P1-04 LSTM 家族对比首轮落地摘要

## 结论

- `P1-04` 已完成首轮对比，3 个候选结构全部训练成功。
- 当前最优候选：`bilstm_ae`（同预算下 `best_valid_loss` 最优）。

## 本次交付

- 模型升级：`source/dts-mlops/metro/src/metro_mlops/models/lstm_autoencoder.py`
- 对比模块：`source/dts-mlops/metro/src/metro_mlops/training/compare_lstm_family.py`
- 对比脚本：`source/dts-mlops/metro/scripts/run-p1-04-lstm-family-compare.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/family-comparison.csv`
- `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/family-comparison-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/apply-best-family-config.sh`

## 关键指标

- `candidate_count`: `3`
- `successful_count`: `3`
- `best_candidate`: `bilstm_ae`
- `best_valid_loss`: `0.29583954427646114`
