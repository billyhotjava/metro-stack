# P2-04 模型治理门禁（注册/灰度/回滚）v2

`status`: `done`
`priority`: `P2`

## 目标

完善模型注册、审批、灰度发布、回滚与审计的治理闭环。

## 范围

- 模型元数据、版本策略、环境隔离。
- 灰度发布策略与回滚触发条件。
- 发布审批流与审计留痕。

## 子任务

1. 更新模型注册表结构与状态机。
2. 增加灰度发布与回滚自动化脚本。
3. 建立发布门禁检查清单。
4. 输出治理流程 runbook。

## 验收标准

- 任一版本可追踪、可灰度、可回滚。
- 关键发布动作具备审计记录与证据链。

## 风险与回滚

- 风险：发布流程复杂度上升影响交付效率。
- 回滚：提供“快通道”仅用于紧急修复并补审计。

## 已完成进展（2026-02-22）

- 已新增治理自动化脚本：`source/dts-mlops/metro/scripts/run-p2-04-model-governance-v2.sh`
- 已完成注册/灰度/门禁/回滚演练，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p2-04/20260222T180111/model-registry.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-04/20260222T180111/release-gate-checklist.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-04/20260222T180111/registry-summary.json`
