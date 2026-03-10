# Metro PR Program

日期: 2026-03-09
状态: active
负责人模式: 以角色 owner 为准，具体人名后续在执行期补充

## 目标

把 `metro-stack` 从 `dts-stack v3.0.1` 的行业分叉，收敛为运行在 DTS 宿主之上的独立 `Metro AppPack` 仓库，并完成从“可重构”到“可安装、可验证、可决策化”的分阶段切换。

## 规划原则

- 宿主能力留在 `dts-stack`
- 地铁行业资产留在 `metro-stack`
- Pack 不再维护平台分叉壳
- 运行产物不再写入 `worklog`
- 交付链必须覆盖构建、校验、发布、宿主加载
- legacy 只做归档，不再承担主链路职责

## Owner 角色约定

- `Pack Arch`: Pack 架构与边界收敛
- `Pack Backend`: Metro RPC 后端、脚本、运行时
- `Pack Frontend`: Remote frontend 与前端交付
- `Pack DevOps`: 构建、镜像、发布、宿主投递
- `DTS Host`: `dts-stack` 宿主接入、Catalog、安装链
- `Security/HITL`: 权限、审计、人工接管链路

## Sprint 概览

| Sprint | 主题 | Owner(角色) | 预计工期 | 状态 | 里程碑闸口 |
|---|---|---|---|---|---|
| `metro-pr-sprint-1` | 仓库重基线与 Pack 骨架 | `Pack Arch` | 4d | DONE | 仓库主结构完成收敛 |
| `metro-pr-sprint-2` | Runtime 解耦与本地交付链 | `Pack Backend` + `Pack Frontend` + `Pack DevOps` | 6d | DONE | Pack 可本地运行并构建 ZIP |
| `metro-pr-sprint-3` | DTS 宿主接入与全链路验证 | `DTS Host` + `Pack Backend` + `Pack Frontend` | 4d | TODO | 宿主完成安装、RPC、remote load 验证 |
| `metro-pr-sprint-4` | 决策层增强与最终切换 | `Pack Arch` + `Security/HITL` | 4d | TODO | Pack 升级为决策包并完成最终切换 |

## Task 总览

| ID | 任务 | Sprint | Owner(角色) | 优先级 | 预计工期 | 状态 |
|---|---|---|---|---|---|---|
| `metro-pr-01` | 仓库重基线与 legacy 归档 | `metro-pr-sprint-1` | `Pack Arch` | P0 | 1.5d | DONE |
| `metro-pr-02` | 地铁领域资产迁移 | `metro-pr-sprint-1` | `Pack Backend` | P0 | 1.5d | DONE |
| `metro-pr-03` | Pack 契约与 ontology 初始化 | `metro-pr-sprint-1` | `Pack Arch` | P0 | 1d | DONE |
| `metro-pr-04` | RPC 后端适配层 | `metro-pr-sprint-2` | `Pack Backend` | P0 | 2d | DONE |
| `metro-pr-05` | runtime 路径去 worklog 化 | `metro-pr-sprint-2` | `Pack Backend` | P0 | 1.5d | DONE |
| `metro-pr-06` | remote frontend 与本地运行链 | `metro-pr-sprint-2` | `Pack Frontend` | P1 | 1.5d | DONE |
| `metro-pr-07` | Pack 构建、校验、发布脚本 | `metro-pr-sprint-2` | `Pack DevOps` | P0 | 1d | DONE |
| `metro-pr-08` | DTS 宿主安装与 Catalog 验证 | `metro-pr-sprint-3` | `DTS Host` | P0 | 1d | TODO |
| `metro-pr-09` | RPC Skill E2E 与权限校验 | `metro-pr-sprint-3` | `DTS Host` + `Pack Backend` | P0 | 1.5d | TODO |
| `metro-pr-10` | remote frontend 宿主侧加载验证 | `metro-pr-sprint-3` | `DTS Host` + `Pack Frontend` | P1 | 1d | TODO |
| `metro-pr-11` | Decision Task 与 Prompt Pack | `metro-pr-sprint-4` | `Pack Arch` | P1 | 2d | TODO |
| `metro-pr-12` | 审计、HITL、legacy 最终切换 | `metro-pr-sprint-4` | `Security/HITL` + `Pack Arch` | P0 | 2d | TODO |

## 当前落点

- 新仓主结构已经存在: `backend/`, `frontend/`, `pack/`, `runtime/`, `scripts/`
- 旧平台分叉已归档到 `legacy/platform-fork/`
- 当前蓝图文档见 `worklog/v3.0.1/MLops/metro/report/metro-apppack-one-shot-refactor-blueprint.md`
- 当前 Pack 已具备本地运行、ZIP 构建、结构校验与发布脚本

## 关键依赖

- DTS 宿主 `v2.5.0` 的 AppPack Runtime、Catalog 与 remote loader
- `dts-bootstrap pack validate` 或本地 fallback 校验逻辑
- 宿主可访问的 backend/frontend 服务地址
- 宿主可写的外部 Pack 目录，例如 `/opt/dts/packs`

## 里程碑完成定义

- M1: 仓库完成去平台壳化，Pack 契约可读
- M2: Pack 可本地运行、可构建、可发布
- M3: Pack 在 DTS 宿主中安装成功，技能与 remote frontend 可被宿主调用
- M4: Pack 具备决策任务模板、审计与 HITL，legacy 完成最终退场

## 下一里程碑

执行 `metro-pr-sprint-3`，把 `metro-pack.zip` 实际挂到 DTS 宿主的 `/opt/dts/packs`，并完成 `install-from-source`、Catalog、remote frontend、RPC Skill 的宿主侧联调。
