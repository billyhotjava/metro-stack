# metro-pr-06: remote frontend 与本地运行链

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-2`
Owner(角色): `Pack Frontend`
优先级: P1
预计工期: 1.5d
前置依赖: `metro-pr-03`

## 目标

把原地铁独立前端收敛为 DTS 宿主可加载的 remote frontend，并补齐最小本地运行链。

## 背景

宿主不接受“整站嵌入”，它需要的是 remote module。与此同时，Pack 仓本身也需要一套最小本地运行方式，便于独立开发。

## 输入前提

- 宿主 remote loader 的导出模型已经明确
- Pack manifest 已声明 frontend 元数据

## 范围

- `frontend/` remote module 工程
- `run-backend-dev.sh`
- `run-frontend-preview.sh`
- `docker-compose.pack.yml`

## 非目标

- 不在本任务中做宿主侧菜单可见性验证
- 不在本任务中做完整视觉设计升级

## 实施拆解

- [x] 用 remote module 模式收敛 frontend 工程
- [x] 新建 `PackDashboard` 作为宿主可加载入口
- [x] 提供 backend/frontend 的本地启动和 preview 脚本

## 交付物

- `frontend/src/pages/PackDashboard.tsx`
- `frontend/dist/remoteEntry.js`
- `scripts/run-backend-dev.sh`
- `scripts/run-frontend-preview.sh`
- `docker-compose.pack.yml`

## 风险

- frontend 依赖不能再使用 DTS 主仓的 `workspace:*`，否则独立构建会失败

## 验收清单

- [x] frontend 可构建出 `remoteEntry.js`
- [x] 本地可分别启动 backend 与 frontend
- [x] manifest 中的 frontend 地址模型与 remote 输出文件一致
