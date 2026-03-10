# metro-pr-sprint-2: Runtime 解耦与本地交付链

日期: 2026-03-09
状态: DONE
Owner(角色): `Pack Backend` + `Pack Frontend` + `Pack DevOps`
预计工期: 6d
里程碑闸口: Pack 可本地运行并构建 ZIP

## Sprint 目标

完成 Pack 后端、前端、路径模型与交付脚本的最小闭环，让 `metro-stack` 具备独立开发与独立打包能力。

## 输入前提

- `metro-pr-sprint-1` 已完成
- 新仓主结构与 Pack 契约已经存在
- 宿主侧 AppPack Runtime 契约已明确

## 任务矩阵

| ID | 任务 | Owner(角色) | 优先级 | 估时 | 状态 | 依赖 | 主要输出 |
|---|---|---|---|---|---|---|---|
| `metro-pr-04` | RPC 后端适配层 | `Pack Backend` | P0 | 2d | DONE | `metro-pr-03` | `/health`, `/api/skill/execute` |
| `metro-pr-05` | runtime 路径去 worklog 化 | `Pack Backend` | P0 | 1.5d | DONE | `metro-pr-04` | `METRO_PACK_ROOT` 路径模型 |
| `metro-pr-06` | remote frontend 与本地运行链 | `Pack Frontend` | P1 | 1.5d | DONE | `metro-pr-03` | `remoteEntry.js`, dev 脚本 |
| `metro-pr-07` | Pack 构建、校验、发布脚本 | `Pack DevOps` | P0 | 1d | DONE | `metro-pr-04`, `metro-pr-06` | ZIP 构建/校验/发布脚本 |

## 风险与关注点

- 算法依赖较重，backend 需要区分“轻量运行”与“全量执行”两种模式
- 当前环境不一定具备 `go` / `docker`，所以校验链需要 fallback

## 退出标准

- 后端暴露 `/health` 与 `/api/skill/execute`
- frontend 可产出 `remoteEntry.js`
- Pack ZIP 可构建并通过结构校验

## 完成定义

- [x] 本地运行脚本已具备
- [x] Dockerfile 与 `docker-compose.pack.yml` 已具备
- [x] Pack 构建、校验、发布脚本已具备
