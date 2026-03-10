# metro-pr-07: Pack 构建、校验、发布脚本

日期: 2026-03-09
状态: DONE
归属 Sprint: `metro-pr-sprint-2`
Owner(角色): `Pack DevOps`
优先级: P0
预计工期: 1d
前置依赖: `metro-pr-04`, `metro-pr-06`

## 目标

补齐 Pack ZIP 的构建、校验、发布流程，并对接 DTS 宿主的 `/opt/dts/packs` 扫描模型。

## 背景

没有正式发布链，Pack 虽然能开发，但无法稳定交付给宿主。尤其是 manifest 里的 backend/frontend URL 需要在构建期按环境注入。

## 输入前提

- `pack/` 契约已经稳定
- backend/frontend 的服务地址模型已经明确

## 范围

- `build-metro-pack.sh`
- `validate-pack.sh`
- `publish-pack-to-host.sh`

## 非目标

- 不在本任务中完成宿主安装调用
- 不在本任务中做 Helm/CI 流水线

## 实施拆解

- [x] 支持按环境变量注入 backend/frontend URL
- [x] 构建 ZIP、生成 `checksum.sha256`
- [x] 提供 `go` 缺失场景下的本地 fallback 校验
- [x] 提供发布到宿主外部 Pack 目录的脚本

## 交付物

- `scripts/build-metro-pack.sh`
- `scripts/validate-pack.sh`
- `scripts/publish-pack-to-host.sh`

## 风险

- 当前环境未必安装 `go`、`docker`，脚本必须可降级执行

## 验收清单

- [x] 能构建 `metro-pack.zip`
- [x] 能校验 `pack-manifest.json`、必需文件和 `checksum.sha256`
- [x] 能把 ZIP 发布到宿主扫描目录
