# dts-mlops smoke scripts

## 1) 直接调用 API（容器端口/本地 uvicorn）

```bash
bash services/dts-mlops/scripts/smoke-mlops-api.sh
```

默认地址：`http://127.0.0.1:8080/api`

## 2) 网关路径调用（`/mlops/api`）

```bash
MLOPS_API_BASE="https://bi.example.com/mlops/api" \
MLOPS_INCLUDE_TRUSTED_HEADERS=0 \
MLOPS_AUTH_BEARER="<platform-token>" \
bash services/dts-mlops/scripts/smoke-mlops-api.sh
```

## 3) 平台登录态端到端巡检（登录/菜单/forward-auth/网关）

```bash
PLATFORM_BASE_URL="https://bi.example.com" \
PLATFORM_USERNAME="sysadmin" \
PLATFORM_PASSWORD="***" \
CURL_INSECURE=1 \
bash services/dts-mlops/scripts/e2e-platform-mlops-check.sh
```

## 4) Traefik 路由临时挂载巡检（不改 compose）

```bash
MLOPS_IMAGE="dts-mlops:merge-check-cpu" \
ROUTE_HOST="bi.iae.caep" \
bash services/dts-mlops/scripts/smoke-traefik-route-check.sh
```

说明：
- 该脚本会在 `dts-core`（可配置）网络临时起一个带 Traefik 标签的 `dts-mlops` 容器。
- 验证 `https://<host>/mlops/api/health` 连通性。
- 默认再验证一条带 `platform-forward-auth@file` 的路由，预期返回 `401/403/302/303`。
- 脚本结束后自动清理临时容器。

也可直接传 token（跳过登录）：

```bash
PLATFORM_BASE_URL="https://bi.example.com" \
PLATFORM_ACCESS_TOKEN="<platform-access-token>" \
CURL_INSECURE=1 \
bash services/dts-mlops/scripts/e2e-platform-mlops-check.sh
```

也可通过构建脚本触发：

```bash
bash builds/dts-build.sh --verify-mlops
```

## 常用参数

- `MLOPS_API_BASE`：API 基地址
- `MLOPS_TASK_ID`：用于 dry-run 的任务，默认 `P0-01`
- `MLOPS_CHECK_AUTH`：是否校验未鉴权访问（`1|0`，默认 `1`）
- `MLOPS_INCLUDE_TRUSTED_HEADERS`：是否注入 `X-DTS-*`（默认 `1`）
- `MLOPS_AUTH_BEARER`：网关模式 Bearer Token（可选）
- `MLOPS_AUTH_COOKIE`：网关模式 Cookie（可选）
- `PLATFORM_BASE_URL`：平台域名（如 `https://bi.example.com`）
- `PLATFORM_API_BASE`：平台 API 基地址（默认 `${PLATFORM_BASE_URL}/api`）
- `PLATFORM_USERNAME`/`PLATFORM_PASSWORD`：登录凭证
- `PLATFORM_ACCESS_TOKEN`：已登录 token（有值时跳过登录）
- `CHECK_MENU`：是否检查 `/api/menu/tree` 中存在 `/mlops`（默认 `1`）
- `CHECK_FORWARD_AUTH`：是否检查 `/api/forward-auth`（默认 `1`）
- `CHECK_GATEWAY`：是否检查 `/mlops` 与 `/mlops/api/*`（默认 `1`）
- `DTS_MLOPS_METRO_REQUIREMENTS_FILE`：构建 `dts-mlops` 镜像时选择依赖文件（默认 `requirements.txt`，GPU 可用 `requirements-gpu.txt`）
