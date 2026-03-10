# metro-pr-11: Decision Task 与 Prompt Pack

日期: 2026-03-09
状态: TODO
归属 Sprint: `metro-pr-sprint-4`
Owner(角色): `Pack Arch`
优先级: P1
预计工期: 2d
前置依赖: `metro-pr-09`, `metro-pr-10`

## 目标

把当前 Metro 技能从“脚本面板”升级为 DTS 语义下的决策任务与 Prompt 资产。

## 背景

前几个 sprint 解决的是“Pack 能被安装和调用”。但 DTS 的长期定位不是脚本集成平台，而是决策系统，因此 Metro Pack 需要继续向 Decision Task 和 Prompt Pack 升级。

## 输入前提

- Metro Skill 已能在宿主侧被调用
- frontend、Catalog、权限链路已稳定

## 范围

- Persona / Prompt
- Task template
- 技能到决策任务的编排映射

## 非目标

- 不在本任务中做全行业知识库建设
- 不在本任务中替代宿主的 Task Orchestrator

## 实施拆解

- [ ] 识别 2 到 3 条高价值地铁决策流程
- [ ] 为这些流程定义 Prompt、Persona 与 Task 模板
- [ ] 建立 Skill 到决策任务模板的映射说明

## 交付物

- `pack/prompts/`
- 决策任务模板文档
- Skill 与 Task 的映射说明

## 风险

- 如果模板过于贴近实现脚本，会失去决策层抽象价值

## 验收清单

- [ ] 至少形成 2 条可复用的地铁决策任务模板
- [ ] Prompt 与技能边界清晰，可供宿主编排
- [ ] Persona/Prompt 结构能被后续 Pack 扩展复用
