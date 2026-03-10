# metro-pr-04: RPC 后端适配层

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-2`
Owner(角色): `Pack Backend`
优先级: P0
预计工期: 2d
前置依赖: `metro-pr-03`

## 目标

把原独立 `dts-mlops/app` 控制台 API 改造成 DTS Pack 可调用的 RPC Skill 后端。

## 背景

原后端是“独立运维控制台”，而 DTS 宿主需要的是标准 RPC Skill 契约。如果不补这个适配层，宿主无法把 Metro 能力当作 Pack Skill 调用。

## 输入前提

- Pack manifest 已声明 RPC 技能
- Metro 任务与 `P0-P3` 任务映射关系已梳理

## 范围

- 新建 `backend/src/metro_pack_service`
- 补齐 `GET /health`
- 补齐 `POST /api/skill/execute`
- 增加 `skill_catalog` 与请求模型

## 非目标

- 不把所有原运维 API 全量搬进 Pack 契约
- 不在本任务中完成宿主侧权限联调

## 实施拆解

- [x] 重构配置层，支持独立 Pack 目录模型
- [x] 定义 Skill 请求/响应模型与 skill catalog
- [x] 将技能调用映射到 `TaskRunner` 的 task/stage 执行

## 交付物

- `backend/src/metro_pack_service/main.py`
- `backend/src/metro_pack_service/skill_catalog.py`
- `backend/src/metro_pack_service/models.py`

## 风险

- TaskRunner 仍以脚本为核心，后续如改成原生 Python 编排需要继续抽象

## 验收清单

- [x] DTS 宿主能够通过 RPC 契约调用 Metro Skill
- [x] Skill 与原 `P0-P3` 任务有清晰映射
- [x] 服务暴露 `/health` 与 `/api/skill/execute`
