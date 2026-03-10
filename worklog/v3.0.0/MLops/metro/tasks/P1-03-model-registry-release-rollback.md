# P1-03 模型注册、发布与回滚

`status`: `done`
`priority`: `P1`

## 目标

建立模型生命周期治理能力，保证模型可追溯、可回滚。

## 范围

- 模型元数据：版本、参数、指标、审批记录
- 发布策略：灰度/全量
- 回滚策略：按版本快速切换

## 子任务

1. 设计模型注册表结构与 API。
2. 实现模型包入库、版本状态流转（draft/staging/prod）。
3. 实现评分服务按版本拉取模型。
4. 实现一键回滚并记录审计轨迹。

## 验收标准

- 任意告警事件可追溯到具体模型版本。
- 回滚操作可在目标时间内完成并生效。

## 风险与回滚

- 风险：模型版本与评分配置不一致。
- 回滚：版本与配置强绑定发布，不允许单边变更。

## 已完成进展（2026-02-20）

- 已落地模型注册表与状态流转 CLI：`source/dts-mlops/metro/src/metro_mlops/registry/model_registry.py`。
- 已落地一键验证入口：`source/dts-mlops/metro/scripts/run-p1-03-model-registry.sh`。
- 已完成首轮“注册 -> staging -> prod -> 回滚”闭环：
  - `worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/model-registry.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/registry-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/resolved-prod.json`
- 已完成“评分服务按版本拉取模型”验证（通过 registry 解析 prod 模型执行评分）：
  - `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193634/stream-summary.json`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p1-03-model-registry-first-pass.md`。
