# metro-pr-12: 审计、HITL、legacy 最终切换

日期: 2026-03-09
状态: TODO
归属 Sprint: `metro-pr-sprint-4`
Owner(角色): `Security/HITL` + `Pack Arch`
优先级: P0
预计工期: 2d
前置依赖: `metro-pr-11`

## 目标

把 Metro AppPack 的关键执行链路对齐 DTS 宿主的审计、HITL 和最终切换要求。

## 背景

如果 Metro Pack 只有技能与页面，没有审计、人工兜底和正式 cutover 策略，那它仍然只是演示级行业包，不能进入真实决策场景。

## 输入前提

- 宿主已完成 Pack 安装与联调
- Decision Task 与 Prompt 模型已具备初版

## 范围

- 审计字段映射
- 人工接管与专家回退
- legacy 最终切换策略

## 非目标

- 不在本任务中重写宿主安全框架
- 不在本任务中删除全部 legacy 归档文件

## 实施拆解

- [ ] 识别高风险 Skill 与需要人工兜底的动作
- [ ] 定义宿主审计字段与 Pack 执行记录的映射
- [ ] 编写最终 cutover runbook 与 legacy 退役边界

## 交付物

- 审计与 HITL 接入说明
- cutover runbook
- legacy 清理边界文档

## 风险

- 一旦切换边界不清，legacy 目录可能在生产中被继续依赖

## 验收清单

- [ ] 关键 Skill 具备可追踪执行记录
- [ ] 高风险动作可人工兜底
- [ ] legacy 不再承载任何主链路运行职责
