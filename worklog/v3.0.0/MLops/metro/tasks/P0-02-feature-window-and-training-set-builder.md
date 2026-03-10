# P0-02 特征滑窗与训练集构建

`status`: `done`
`priority`: `P0`

## 目标

将原始时序数据转换为 LSTM-AE 可直接消费的训练/验证样本。

## 范围

- 特征来源：`general` 主表（优先）
- 样本形式：`[window, feature]` 张量
- 输出格式：Parquet/NPZ（带元数据）

## 子任务

1. 定义特征选择策略（核心协议特征 + 可选业务特征）。
2. 定义滑窗参数（window size、stride、warmup）。
3. 落地归一化与反归一化工件（scaler artifact）。
4. 生成训练/验证集，并固化切分规则（按时间切分）。

## 验收标准

- 能稳定生成可复现的训练集（同输入同参数得到同结果）。
- 训练集产物包含版本信息、参数快照和数据指纹。

## 风险与回滚

- 风险：窗口参数不当导致过拟合或漏报。
- 回滚：保留多组参数模板，允许快速切换回 baseline 组合。

## 已完成进展（2026-02-20）

- 已落地样本构建脚本：`source/dts-mlops/metro/src/metro_mlops/datasets/build_lstm_ae_dataset.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`。
- 已输出首轮样本产物：
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/features.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/windows.jsonl`
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/dataset-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/selected-features.txt`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p0-02-dataset-build-first-pass.md`。
- 已完成实现目录迁移：数据构建实现与入口已归档到 `source/dts-mlops/metro`。
- 已完成稳定复跑验证：
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930/dataset-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930/run.log`
