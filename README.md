# Metro AppPack

`metro-stack` 已从整套 `dts-stack` 行业分叉，收敛为面向地铁行业的独立 `AppPack` 仓库。

当前主结构：

- `pack/`
  DTS 宿主识别的 Pack 契约文件，包括 `pack-manifest.json`、菜单、权限和 ontology。
- `backend/`
  Pack 后端与地铁领域算法代码。`backend/src/metro_pack_service` 提供 `GET /health` 和 `POST /api/skill/execute`。
- `frontend/`
  Remote frontend 模块，当前导出 `PackDashboard`。
- `runtime/`
  运行时第三方资产和产物目录。默认证据输出落到 `runtime/artifacts/`。
- `scripts/`
  Pack 级辅助脚本。`build-metro-pack.sh` 用于打包 `pack/`。
- `worklog/`
  保留原始设计与演进日志。
- `legacy/`
  归档的旧 DTS 平台分叉，不再作为当前开发入口。

## Quick Start

后端：

```bash
/opt/prod/dts/rdc/app-stack/metro-stack/scripts/run-backend-dev.sh
```

前端：

```bash
/opt/prod/dts/rdc/app-stack/metro-stack/scripts/run-frontend-preview.sh
```

Pack 契约打包：

```bash
/opt/prod/dts/rdc/app-stack/metro-stack/scripts/build-metro-pack.sh
```

## DTS Host Integration

- 宿主 DTS 通过 [pack/pack-manifest.json](/opt/prod/dts/rdc/app-stack/metro-stack/pack/pack-manifest.json) 识别本 Pack。
- 后端 RPC 入口是 [backend/src/metro_pack_service/main.py](/opt/prod/dts/rdc/app-stack/metro-stack/backend/src/metro_pack_service/main.py) 暴露的 `/api/skill/execute`。
- 前端 remote module 入口是 [frontend/src/index.tsx](/opt/prod/dts/rdc/app-stack/metro-stack/frontend/src/index.tsx) 导出的 `PackDashboard`。
- `scripts/build-metro-pack.sh` 支持通过 `METRO_PACK_BACKEND_URL` 与 `METRO_PACK_FRONTEND_URL` 在打包时注入真实服务地址。
- 发布到宿主扫描目录可使用 [publish-pack-to-host.sh](/opt/prod/dts/rdc/app-stack/metro-stack/scripts/publish-pack-to-host.sh)。

## Current Status

- 已完成：主结构收敛、Pack 契约补齐、RPC 后端骨架、remote frontend 骨架、脚本路径去 `worklog` 化、本地运行脚本、Pack 自身 compose 与 Dockerfile。
- 未完成：宿主侧安装联调、前后端镜像实际发布、旧 `legacy/` 目录进一步裁剪。

## Legacy

旧平台分叉已归档到 [legacy/README.md](/opt/prod/dts/rdc/app-stack/metro-stack/legacy/README.md)。除非明确做历史追溯或资产抽取，不应继续在 `legacy/` 下开发。
