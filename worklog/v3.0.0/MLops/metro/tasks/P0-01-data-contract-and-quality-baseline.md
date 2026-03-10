# P0-01 数据契约与质量基线

`status`: `done`
`priority`: `P0`

## 目标

统一地铁信号数据契约，形成可训练输入基线，避免后续训练与评分口径漂移。

## 范围

- 输入目录：`/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708/`
- 数据对象：`general`、`traffic_source` 两类工作表
- 输出对象：字段字典、时间对齐规则、缺失值/异常值处理规则

## 子任务

1. 输出字段字典（字段含义、类型、取值范围、是否必填）。
2. 确定统一时间粒度（秒/分钟）与时区策略。
3. 形成缺失值、异常尖峰、重复点处理策略。
4. 产出质量基线报表（空值率、异常率、时间连续性）。

## 验收标准

- 形成可审阅的数据契约文档并冻结版本。
- 任意一批输入数据可按契约自动校验并给出通过/失败结论。

## 风险与回滚

- 风险：源数据口径变更导致训练特征错位。
- 回滚：引入契约版本号，保留上一版本解析器并支持回放。

## 已完成进展（2026-02-20）

- 已输出优先级矩阵：`worklog/v3.0.0/MLops/metro/report/task-priority-matrix.md`。
- 已输出数据契约文档 v1：`worklog/v3.0.0/MLops/metro/report/metro-data-contract-v1.md`。
- 已落地契约校验脚本：`source/dts-mlops/metro/src/metro_mlops/contracts/validate_xls_contract.py`。
- 已落地执行入口：`source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`。
- 已生成校验证据：`worklog/v3.0.0/MLops/metro/raw/contract-validation-20260220T155118.json`。
- 已生成校验快照：`worklog/v3.0.0/MLops/metro/raw/contract-validation-20260220T155118.md`。
- 已完成实现目录迁移：脚本代码从 `worklog` 迁至 `source/dts-mlops/metro`。
