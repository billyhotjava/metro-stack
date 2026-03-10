# P0 启动链路门禁清单（v3.0.1）

## 链路步骤

1. 数据契约校验（P0-01）
2. 六文件样本构建（P0-02）
3. LSTM-AE 基线训练（P0-03）
4. 离线评分与事件聚合（P0-04）

## 通过标准

| Step | 核心输入 | 核心输出 | 门禁条件 | 状态 |
|---|---|---|---|---|
| P0-01 | `data_20250708/*.xls` | `contract-validation*.json` | `error_count == 0` | pass |
| P0-02 | 6 文件 + 窗口参数 | `dataset-summary.json` | `row_count > 0 && window_count > 0` | pass |
| P0-03 | `features/windows/selected-features` | `model.pt + training-metrics.json` | `best_valid_loss` 有效且产物可加载 | pass |
| P0-04 | `model + dataset` | `scoring-summary.json + alert-events.csv` | `window_count > 0 && threshold > 0` | pass |

## 首轮证据（2026-02-22）

- P0-01：`worklog/v3.0.1/MLops/metro/raw/contract-validation-20260222T161753.json`
- P0-02：`worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-summary.json`
- P0-03：`worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/training-metrics.json`
- P0-04：`worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/scoring-summary.json`
