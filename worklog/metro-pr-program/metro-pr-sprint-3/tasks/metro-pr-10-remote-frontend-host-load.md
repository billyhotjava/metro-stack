# metro-pr-10: remote frontend 宿主侧加载验证

日期: 2026-03-09
状态: TODO
归属 Sprint: `metro-pr-sprint-3`
Owner(角色): `DTS Host` + `Pack Frontend`
优先级: P1
预计工期: 1d
前置依赖: `metro-pr-08`

## 目标

验证宿主能根据 Pack Catalog 正确加载 `Metro AppPack` 的 remote frontend。

## 背景

Pack frontend 能独立构建并不代表宿主能加载。真正的风险点在于 remote URL、菜单注册、路由挂载与共享依赖的一致性。

## 输入前提

- 宿主 Catalog 中已有正确的 `remoteEntryUrl`
- frontend 服务可从宿主网络访问
- 宿主 remote loader 已启用

## 范围

- 宿主加载 `remoteEntry.js`
- 验证 `PackDashboard` 路由注册
- 校验菜单与页面可见性

## 非目标

- 不在本任务中做完整 UI 设计验收
- 不在本任务中做多页面 remote module 扩展

## 实施拆解

- [ ] 验证宿主读取 Catalog 并请求 `remoteEntry.js`
- [ ] 验证 `/expert/metro/dashboard` 路由能打开
- [ ] 验证菜单与页面可见性与权限模型一致

## 交付物

- 宿主页面加载记录
- 远程组件加载结果
- 菜单显示校验记录

## 风险

- 宿主与 Pack frontend 的跨域、反代或静态资源路径不一致时最容易失败

## 验收清单

- [ ] 宿主能在 `/expert/metro/dashboard` 成功打开远程页面
- [ ] 页面不依赖宿主重新构建
- [ ] 菜单注册与前端实际可见性一致
