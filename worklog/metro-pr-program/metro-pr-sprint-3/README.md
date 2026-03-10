# metro-pr-sprint-3: DTS 宿主接入与全链路验证

日期: 2026-03-09
状态: TODO
Owner(角色): `DTS Host` + `Pack Backend` + `Pack Frontend`
预计工期: 4d
里程碑闸口: 宿主完成安装、RPC、remote load 验证

## Sprint 目标

把 `Metro AppPack` 真正接到当前 `dts-stack` 宿主里，完成安装、Catalog、RPC、remote frontend 的宿主侧联调。

## 输入前提

- `metro-pr-sprint-2` 已完成
- `metro-pack.zip` 可构建并通过结构校验
- 宿主侧具备可用的 Pack 安装接口与外部 Pack 目录

## 任务矩阵

| ID | 任务 | Owner(角色) | 优先级 | 估时 | 状态 | 依赖 | 主要输出 |
|---|---|---|---|---|---|---|---|
| `metro-pr-08` | DTS 宿主安装与 Catalog 验证 | `DTS Host` | P0 | 1d | TODO | `metro-pr-07` | 安装记录、Catalog 结果 |
| `metro-pr-09` | RPC Skill E2E 与权限校验 | `DTS Host` + `Pack Backend` | P0 | 1.5d | TODO | `metro-pr-08` | E2E 调用结果、权限矩阵 |
| `metro-pr-10` | remote frontend 宿主侧加载验证 | `DTS Host` + `Pack Frontend` | P1 | 1d | TODO | `metro-pr-08` | 宿主侧远程页面加载结果 |

## 风险与关注点

- 当前环境若缺 `docker`、反向代理或域名映射，联调可能需要简化拓扑
- 宿主权限模型和 Pack trusted headers 需要一致，否则会出现“功能可见但不可执行”

## 退出标准

- 宿主能成功安装 `metro-pack.zip`
- `AppPack Catalog` 出现 `metro-pack`
- 宿主页面能加载 `remoteEntry.js`
- 宿主能调用至少 2 个 Metro RPC Skill

## 完成定义

- [ ] 已验证 `install-from-source`
- [ ] 已验证 Catalog 元数据
- [ ] 已验证 RPC Skill E2E
- [ ] 已验证 remote frontend 宿主加载
