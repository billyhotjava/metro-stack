# metro-pr-09: RPC Skill E2E 与权限校验

日期: 2026-03-09
状态: TODO
归属 Sprint: `metro-pr-sprint-3`
Owner(角色): `DTS Host` + `Pack Backend`
优先级: P0
预计工期: 1.5d
前置依赖: `metro-pr-08`

## 目标

验证宿主调用 Metro RPC Skill 的完整链路，包括用户头、权限和执行结果。

## 背景

Pack 已实现 RPC 后端，但这只是“接口可用”。只有宿主带着用户、角色、权限上下文调用 Skill，并返回符合 DTS 预期的结果，才能算真正完成集成。

## 输入前提

- 宿主已成功安装 `metro-pack`
- backend 服务已可从宿主网络访问
- trusted headers 与权限模型已配置

## 范围

- 至少验证 `metro-contract-validate`
- 至少验证 `metro-dataset-build` 或 `metro-alert-score`
- 校验 trusted headers 和 permission gate

## 非目标

- 不在本任务中做全部 Skill 覆盖
- 不在本任务中做 Prompt/Decision Task 集成

## 实施拆解

- [ ] 设计宿主发起 RPC Skill 调用的最小测试样例
- [ ] 验证具备权限时的正常执行结果
- [ ] 验证权限不足或缺 trusted headers 时的拒绝结果

## 交付物

- Skill 调用样例
- 响应与日志记录
- 权限通过/拒绝行为说明

## 风险

- Skill 真正执行可能依赖较重的 ML 环境，需要区分 dry-run 与 real-run

## 验收清单

- [ ] 宿主触发 Skill 能拿到符合 RPC 契约的返回结构
- [ ] 至少 1 个执行成功案例被记录
- [ ] 权限不足时返回明确的拒绝结果
