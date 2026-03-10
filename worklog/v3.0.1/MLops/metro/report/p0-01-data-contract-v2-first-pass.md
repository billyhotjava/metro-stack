# P0-01 数据契约 v2 首轮落地摘要

## 结论

- `P0-01` 已完成首轮闭环，6 个 `.xls` 文件已完成 v2 契约扫描与质量评分。
- 当前结果：`error_count=0`，`warning_count=2`，总体质量等级 `warn`（主要受特征稳定性指标影响）。

## 本次交付

- 校验器升级：`source/dts-mlops/metro/src/metro_mlops/contracts/validate_xls_contract.py`
- 契约 schema：`source/dts-mlops/metro/config/contracts/metro_xls_contract_v2.schema.json`
- 脚本升级：`source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`

## 产物证据

- 校验结果：`worklog/v3.0.1/MLops/metro/raw/contract-validation-20260222T161753.json`
- 字段映射：`worklog/v3.0.1/MLops/metro/raw/contract-field-map-20260222T161753.json`
- 契约 schema：`worklog/v3.0.1/MLops/metro/raw/contract-schema-20260222T161753.json`

## 核心观察

- `general` 特征并非每个时段一致，6 文件 union 特征数为 `160`。
- `traffic_source` 列数均为 `256`，列口径一致。
- 检测到 1 个时段存在时间乱序告警（general 与 traffic 各 1 条），未阻塞流程。

## 对后续任务影响

- `P0-02` 可直接消费 `field_mapping` 的 canonical 特征与缺失清单。
- `P0-03` 训练前需先完成“特征选择与缺失策略”固化，避免稳定性评分拖低。
