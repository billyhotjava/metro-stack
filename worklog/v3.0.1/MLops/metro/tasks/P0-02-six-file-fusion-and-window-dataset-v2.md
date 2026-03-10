# P0-02 六文件融合与滑窗样本集 v2

`status`: `done`
`priority`: `P0`

## 目标

把 6 文件融合为统一多变量训练样本，输出标准化窗口数据集。

## 范围

- 时间对齐、重采样、插值和归一化策略。
- 多变量滑窗切片和窗口标签槽位（支持后续弱监督）。
- 训练/验证/回放分片与可复现数据版本。

## 子任务

1. 定义窗口长度、步长、重叠率标准。
2. 落地融合流水线并导出 `features/windows/summary`。
3. 建立可复现实验输入（dataset id + config hash）。
4. 输出样本统计与异常分布初步报告。

## 验收标准

- 可一键生成同口径数据集并可重放。
- `dataset-summary` 能支撑 P0-03 训练直接启动。

## 风险与回滚

- 风险：窗口策略不当导致异常被稀释。
- 回滚：并行保留短窗与长窗双基线配置。

## 已完成进展（2026-02-22）

- 已升级样本构建器：`source/dts-mlops/metro/src/metro_mlops/datasets/build_lstm_ae_dataset.py`
  - 新增 `dataset_id`、`config_hash`、`source_fingerprint`
  - 新增 `dataset-config.json`、`feature-map.json`
  - 新增时段连续性指标（`segment_gaps`）
  - 新增异常分布初步指标（`outlier_feature_top20_z4`、`row_sparsity_summary`）
- 已升级一键脚本输出目录到 v3.0.1：`source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`
- 已完成 6 文件融合实跑，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-config.json`
  - `worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/feature-map.json`
