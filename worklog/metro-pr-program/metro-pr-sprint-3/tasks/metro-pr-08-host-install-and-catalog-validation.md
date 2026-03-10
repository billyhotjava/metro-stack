# metro-pr-08: DTS 宿主安装与 Catalog 验证

日期: 2026-03-09
状态: TODO
归属 Sprint: `metro-pr-sprint-3`
Owner(角色): `DTS Host`
优先级: P0
预计工期: 1d
前置依赖: `metro-pr-07`

## 目标

验证 `metro-pack.zip` 能通过 DTS 宿主的外部 Pack 目录和安装 API 被识别、安装和登记。

## 背景

当前 `metro-stack` 已能生成 Pack ZIP，但只有在宿主侧完成安装、解析和 Catalog 登记后，才能说明它真的从“仓库重构”进入了“平台可接入”阶段。

## 输入前提

- `metro-pack.zip` 已可构建并通过校验
- 宿主外部 Pack 目录可写，例如 `/opt/dts/packs`
- 宿主具备 `install-from-source` 接口

## 范围

- 发布 Pack ZIP 到 `/opt/dts/packs`
- 调用 `install-from-source`
- 检查 Pack 安装状态与 Catalog 记录

## 非目标

- 不在本任务中做 Skill E2E
- 不在本任务中做 remote frontend 页面可见性验证

## 实施拆解

- [ ] 发布 ZIP 到宿主外部 Pack 目录
- [ ] 调用宿主安装接口并记录请求/响应
- [ ] 验证宿主 `AppPack` 列表与 Catalog 记录

## 交付物

- 宿主安装记录
- Catalog 截图或接口响应
- 已安装 Pack 元数据校验记录

## 风险

- 宿主若缓存旧版本 ZIP 或旧 Catalog，会导致“已安装但元数据未刷新”

## 验收清单

- [ ] 宿主 `AppPack` 列表出现 `metro-pack`
- [ ] `remoteEntryUrl`、skills、ontology 元数据在 Catalog 中可见
- [ ] 安装来源路径与版本号记录明确
