# metro-pr-01: 仓库重基线与 legacy 归档

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-1`
Owner(角色): `Pack Arch`
优先级: P0
预计工期: 1.5d
前置依赖: -

## 目标

把 `metro-stack` 顶层入口从旧平台分叉切换为独立 AppPack 仓库入口。

## 背景

旧 `metro-stack` 顶层以 `source/services/builds/deploy/docker-compose` 为中心，继续保持这种结构会持续误导团队把它当成 DTS 宿主分叉，而不是 Pack 仓库。

## 输入前提

- 已确认 Pack 与 DTS 宿主的边界
- 已确定 legacy 只归档不删除

## 范围

- 顶层主结构收敛为 `backend/`, `frontend/`, `pack/`, `runtime/`, `scripts/`, `worklog/`
- 旧 `source/`, `services/`, `builds/`, `deploy/` 等归档到 `legacy/platform-fork/`
- 改写仓库级 `README.md`

## 非目标

- 不在本任务中删除 legacy 内容
- 不在本任务中完成宿主联调

## 实施拆解

- [x] 识别顶层哪些目录属于平台壳、哪些属于地铁行业资产
- [x] 把旧平台壳整体归档到 `legacy/platform-fork/`
- [x] 改写顶层 `README.md` 和 `legacy/README.md`

## 交付物

- `README.md`
- `legacy/README.md`
- `legacy/platform-fork/`

## 风险

- Git 视角下会出现大量“删除 + 新增”，需要接受结构迁移噪音
- 归档不完整会导致后续任务仍误用旧入口

## 验收清单

- [x] 顶层不再以旧 `docker-compose` 与平台源码作为入口
- [x] 旧壳完整保留但不再作为开发主路径
- [x] 顶层结构与独立 Pack 仓目标一致
