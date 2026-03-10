# metro-pr-03: Pack 契约与 ontology 初始化

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-1`
Owner(角色): `Pack Arch`
优先级: P0
预计工期: 1d
前置依赖: `metro-pr-02`

## 目标

补齐 DTS 宿主识别 `Metro AppPack` 所需的正式 Pack 契约文件。

## 背景

如果 `metro-stack` 没有正式的 manifest、menus 和 ontology，宿主虽然可以看到一个仓库，但无法把它识别成可安装的 Pack。

## 输入前提

- 地铁领域对象、动作、菜单已经有初步模型
- 宿主侧 `pack-manifest.json` 契约字段已经明确

## 范围

- `pack-manifest.json`
- `menus.json`
- `permissions.json`
- `ontology/object-types.json`
- `ontology/link-types.json`
- `ontology/action-types.json`

## 非目标

- 不在本任务中完成 Pack 安装联调
- 不在本任务中完成 Pack Prompt 体系

## 实施拆解

- [x] 定义 Pack 基本元数据与 skill 列表
- [x] 定义 Pack 菜单与权限占位
- [x] 定义 Metro ontology 初始对象、关系与动作

## 交付物

- `pack/pack-manifest.json`
- `pack/config/menus.json`
- `pack/config/permissions.json`
- `pack/ontology/*.json`

## 风险

- ontology 如果定义得过于贴近脚本实现，后面升级成决策层对象会返工

## 验收清单

- [x] Pack 契约具备最小可安装结构
- [x] 技能、remote frontend、ontology 三块元数据可被宿主读取
- [x] Metro 领域对象初版已具备扩展空间
