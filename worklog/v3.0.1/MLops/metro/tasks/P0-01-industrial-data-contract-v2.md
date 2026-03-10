# P0-01 工业数据契约 v2

`status`: `done`
`priority`: `P0`

## 目标

建立工业多变量时序检测所需的数据契约 v2，确保不同来源文件可统一建模。

## 范围

- 字段命名、类型、单位、采样频率、时间戳时区统一。
- 缺失值、异常值、重复值、乱序值处理规则。
- 点位分组（设备/子系统/线路）与标签字典。

## 子任务

1. 扫描 6 个样例文件并输出字段映射表。
2. 固化契约 JSON Schema 与校验脚本接口。
3. 定义质量评分（完整性、一致性、稳定性）阈值。
4. 产出数据契约文档与变更流程。

## 验收标准

- 6 文件均可通过契约校验，异常项可追溯。
- 产出 `contract + quality baseline`，可被后续任务直接消费。

## 风险与回滚

- 风险：字段历史口径不一致导致误判。
- 回滚：保留 v1 契约并附兼容映射层。

## 已完成进展（2026-02-22）

- 已升级契约校验器：`source/dts-mlops/metro/src/metro_mlops/contracts/validate_xls_contract.py`
  - 新增 `contract_version=2.0.0`
  - 新增字段映射汇总（`field_mapping`）
  - 新增质量评分（完整性/一致性/稳定性/总体）
  - 新增 JSON Schema 导出（`contract_schema`）
- 已新增契约版本文件：
  - `source/dts-mlops/metro/config/contracts/metro_xls_contract_v2.schema.json`
  - `source/dts-mlops/metro/config/contracts/README.md`
- 已升级一键脚本：`source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`
  - 输出 `contract-validation-*.json`
  - 输出 `contract-field-map-*.json`
  - 输出 `contract-schema-*.json`
- 已完成 6 文件实跑验证，证据：
  - `worklog/v3.0.1/MLops/metro/raw/contract-validation-20260222T161753.json`
  - `worklog/v3.0.1/MLops/metro/raw/contract-field-map-20260222T161753.json`
  - `worklog/v3.0.1/MLops/metro/raw/contract-schema-20260222T161753.json`
