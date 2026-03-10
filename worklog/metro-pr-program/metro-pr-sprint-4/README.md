# metro-pr-sprint-4: 决策层增强与最终切换

日期: 2026-03-09
状态: TODO
Owner(角色): `Pack Arch` + `Security/HITL`
预计工期: 4d
里程碑闸口: Pack 升级为决策包并完成最终切换

## Sprint 目标

把 Metro AppPack 从“可安装的行业包”继续提升为“可运行的行业决策包”，并完成 legacy 最终切换。

## 输入前提

- `metro-pr-sprint-3` 已完成宿主侧安装与联调
- Metro Skill、Catalog、remote frontend 均已稳定

## 任务矩阵

| ID | 任务 | Owner(角色) | 优先级 | 估时 | 状态 | 依赖 | 主要输出 |
|---|---|---|---|---|---|---|---|
| `metro-pr-11` | Decision Task 与 Prompt Pack | `Pack Arch` | P1 | 2d | TODO | `metro-pr-09`, `metro-pr-10` | `pack/prompts/`, task 模板 |
| `metro-pr-12` | 审计、HITL、legacy 最终切换 | `Security/HITL` + `Pack Arch` | P0 | 2d | TODO | `metro-pr-11` | 审计/HITL 方案、cutover runbook |

## 风险与关注点

- Prompt 和 Decision Task 设计如果脱离宿主能力边界，会重新走回“Pack 自带平台”路线
- legacy 最终切换必须确保不再有运行时回指，否则风险高

## 退出标准

- Pack 内具备面向决策任务的模板与 Prompt
- 关键 Skill 接入审计、HITL、专家兜底
- `legacy/` 只剩归档用途，不再参与主链路

## 完成定义

- [ ] 至少 2 条 Decision Task 模板可复用
- [ ] 高风险动作具备人工接管机制
- [ ] legacy 不再承载任何主链路运行职责
