# metro-pr-sprint-1: 仓库重基线与 Pack 骨架

日期: 2026-03-09
状态: DONE
Owner(角色): `Pack Arch`
预计工期: 4d
里程碑闸口: 仓库主结构完成收敛

## Sprint 目标

完成 `metro-stack` 的一次性重基线，把仓库从“平台分叉”改造成“独立 AppPack 仓库”。

## 输入前提

- 已确认 `metro-stack` 的定位是独立 AppPack 仓库，而不是继续维护 DTS 平台分叉
- 已识别地铁行业资产与宿主平台壳之间的边界

## 任务矩阵

| ID | 任务 | Owner(角色) | 优先级 | 估时 | 状态 | 依赖 | 主要输出 |
|---|---|---|---|---|---|---|---|
| `metro-pr-01` | 仓库重基线与 legacy 归档 | `Pack Arch` | P0 | 1.5d | DONE | - | 新顶层入口、`legacy/` 归档 |
| `metro-pr-02` | 地铁领域资产迁移 | `Pack Backend` | P0 | 1.5d | DONE | `metro-pr-01` | `backend/`, `runtime/` 主资产 |
| `metro-pr-03` | Pack 契约与 ontology 初始化 | `Pack Arch` | P0 | 1d | DONE | `metro-pr-02` | `pack/` 契约文件 |

## 风险与关注点

- 旧目录归档会造成 Git 视角下的大量删除/新增，需要接受“结构性迁移”噪音
- 如果资产抽取不彻底，后续运行时仍会回指 legacy 路径

## 退出标准

- 顶层结构以 `backend/frontend/pack/runtime/scripts` 为主
- 旧 DTS 平台分叉归档到 `legacy/`
- Pack manifest、menus、ontology 基础文件可用

## 完成定义

- [x] 仓库入口已切换为 Metro AppPack
- [x] 旧平台壳不再占据顶层主路径
- [x] Pack 契约文件与 ontology 初版已落地
