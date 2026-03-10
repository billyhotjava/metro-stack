# P0-02 六文件融合与样本集 v2 首轮落地摘要

## 结论

- `P0-02` 已完成首轮闭环，6 文件统一融合样本已可重复生成。
- 已产出可追溯数据版本标识：`dataset_id=metro-lstm-ae-v2-09c6675294b412df-9ddb77a249dd388d`。

## 本次交付

- 样本构建升级：`source/dts-mlops/metro/src/metro_mlops/datasets/build_lstm_ae_dataset.py`
- 一键脚本升级：`source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-config.json`
- `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/feature-map.json`

## 关键指标

- 总行数：`61475`
- union 特征数：`160`
- 选中特征数（缺失率 <= 0.8）：`145`
- 窗口数：`3068`（train=`2454`，valid=`614`）
- 时段衔接：相邻文件 `gap_seconds=1`（连续性正常）

## 对后续任务影响

- `P0-03` 可直接基于 `selected-features.txt` 进入训练。
- `P1` 阶段可消费 `feature-map.json` 做弱标签切片和阈值分层。
