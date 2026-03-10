# metro-pr-02: 地铁领域资产迁移

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-1`
Owner(角色): `Pack Backend`
优先级: P0
预计工期: 1.5d
前置依赖: `metro-pr-01`

## 目标

把真正有行业价值的地铁算法、脚本和第三方适配资产迁入新的 Pack 仓结构。

## 背景

真正需要保留的核心资产不在整套平台壳里，而主要集中在地铁算法、运行脚本、第三方作业适配和地铁业务文档。

## 输入前提

- 新仓的 `backend/` 与 `runtime/` 目录已经建立
- 已明确哪些目录属于行业资产，哪些目录属于宿主平台壳

## 范围

- `backend/src/metro_mlops`
- `backend/config`
- `backend/scripts`
- `runtime/metro`

## 非目标

- 不在本任务中完成 RPC 契约改造
- 不在本任务中完成 frontend 改造

## 实施拆解

- [x] 迁移核心算法代码到 `backend/src/metro_mlops`
- [x] 迁移算法配置与脚本到 `backend/config`、`backend/scripts`
- [x] 迁移第三方运行时资产到 `runtime/metro`

## 交付物

- `backend/src/metro_mlops/`
- `backend/config/`
- `backend/scripts/`
- `runtime/metro/`

## 风险

- 如果迁移后仍有隐式路径依赖，后续执行时会回指 legacy 或旧工作目录

## 验收清单

- [x] 新结构下能定位到核心地铁算法模块
- [x] 旧 `source/dts-mlops/metro` 不再是主开发入口
- [x] 第三方运行脚本已被迁入 `runtime/metro`
