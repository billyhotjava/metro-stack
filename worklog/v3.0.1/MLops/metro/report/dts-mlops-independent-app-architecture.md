# dts-mlops 独立应用接入平台架构方案（v1）

## 1. 目标与边界

### 1.1 目标
- 在 `platform` 门户新增 `dts-mlops` 菜单入口。
- `dts-mlops` 作为独立应用运行（独立 UI + 独立 API + 独立部署单元）。
- 与现有平台登录态、权限模型、审计链路打通，不复制一套账号体系。
- 支持当前 `source/dts-mlops/metro` 的算法能力（LSTM-AE、样本构建、离线评分）向服务化演进。

### 1.2 非目标（本阶段）
- 不在本阶段重做平台统一 RBAC 模型。
- 不在本阶段改造成多租户跨域部署（先走统一域名 path-mount）。

## 2. 现状与缺口（基于仓库代码）

### 2.1 菜单已是后端下发，但尚无 mlops 节点
- 现有可视化入口通过 `externalLink: /analytics` 下发：`source/dts-admin/src/main/resources/config/data/portal-menu-seed.json:350`。
- 角色默认路由也有 `/analytics`：`source/dts-admin/src/main/resources/config/data/role-menu-defaults.json:219`。
- 缺口：没有 `/mlops` 菜单与角色映射。

### 2.2 菜单 section 权限分配有白名单，新增 section 需要后端放行
- `BASE_READ_SECTIONS` 当前仅含 `workbench/portal/services/visual-analytics`：`source/dts-admin/src/main/java/com/yuzhi/dts/admin/service/PortalMenuService.java:72`。
- 角色 -> section 分配从该集合展开：`source/dts-admin/src/main/java/com/yuzhi/dts/admin/service/PortalMenuService.java:1444`。
- 结论：若新增 `mlops` 顶级 section，不改这里会导致部分角色拿不到菜单。

### 2.3 前端“跨应用路径”识别只包含 analytics/dashboards/screen
- 菜单路径外链判定：`source/dts-platform-webapp/src/utils/menuTree.ts:68`。
- 路由组件 hard navigation 判定：`source/dts-platform-webapp/src/routes/components/router-link.tsx:12`。
- 缺口：`/mlops` 默认会被当作平台内部路由，可能出现 404 或错误路由。

### 2.4 平台登录回跳逻辑只针对 /analytics
- `source/dts-platform-webapp/src/pages/sys/login/index.tsx:38`
- `source/dts-platform-webapp/src/pages/sys/login/login-form.tsx:200`
- 缺口：`/mlops` 未纳入跨应用回跳。

### 2.5 网关层已有独立应用模式（analytics）可复用
- `/analytics/api` 和 `/analytics` 的 Traefik 路由完整：`docker-compose-app.yml:352`、`docker-compose-app.yml:387`。
- 平台 SPA 已显式避开 `/analytics` 前缀：`docker-compose-app.yml:447`。
- 结论：`dts-mlops` 可按同构模式接入，风险最低。

### 2.6 统一鉴权中间件存在，但 forward-auth 逻辑当前偏 analytics 特化
- 中间件定义：`services/dts-proxy/dynamic/traefik-dynamic.yml:150`。
- 平台 forward-auth 端点：`source/dts-platform/src/main/java/com/yuzhi/dts/platform/web/rest/ForwardAuthResource.java:34`。
- 当前未授权跳转目标写死 analytics 语义：`source/dts-platform/src/main/java/com/yuzhi/dts/platform/web/rest/ForwardAuthResource.java:39`。

## 3. 推荐架构（建议采用）

## 3.1 总体形态：同域名 Path-Mount 的独立应用
- URL 形态：
  - UI：`https://bi.<domain>/mlops`
  - API：`https://bi.<domain>/mlops/api/*`
- 复用平台登录 token、forward-auth 和 `X-DTS-*` 身份头。
- 好处：
  - 无跨域与 Cookie Domain 问题。
  - 与现有 analytics 接入模式一致，工程成本最低。
  - 便于后续挂接更多行业场景（`/mlops/metro`, `/mlops/power`）。

## 3.2 逻辑分层
- `source/dts-mlops/metro`：算法内核层（数据契约、样本构建、训练、评分）。
- `source/dts-mlops`（新增）：应用服务层（任务编排、模型注册、权限审计、API）。
- `source/dts-mlops-webapp`（新增）：运营控制台（任务、模型、告警、报表）。
- `services/dts-mlops`（新增）：部署态目录（配置、挂载、third_party、产物）。

## 3.3 鉴权与权限
- 网关：所有 `/mlops/api/*` 默认挂 `platform-forward-auth@file`。
- 应用：`dts-mlops-api` 强制校验 `X-DTS-User`，并解析 `X-DTS-Roles`、`X-DTS-Permissions`。
- 菜单权限：在 admin 的菜单可见性中纳入 `mlops` section。
- 业务权限：建议定义独立权限前缀：
  - `mlops.metro.view`
  - `mlops.metro.train`
  - `mlops.metro.release`
  - `mlops.metro.ops`

## 3.4 数据与产物存储
- 元数据（任务/模型版本/实验记录）：PostgreSQL（建议独立库 `dts_mlops`）。
- 模型产物（权重、阈值配置、评估报告）：MinIO（S3 协议）或 `services/dts-mlops/artifacts`。
- 原始/中间数据：保持在数据域目录，不与工作日志混放。

## 3.5 计算执行
- 短期：`dts-mlops-api` 触发本地/容器内任务执行（先确保可用性）。
- 中期：接入 Spark 批训练 + Flink 流式评分（通过作业提交器与运行状态回传）。

## 4. 目录与模块落位（符合你当前要求）

### 4.1 source（实现代码）
- `source/dts-mlops/metro/`：保留并继续沉淀算法实现。
- `source/dts-mlops/`（新增）：
  - `src/main/...` 或 `app/...`（取决于技术栈）
  - `api/`、`scheduler/`、`registry/`、`audit/`、`integration/`
- `source/dts-mlops-webapp/`（新增）：独立前端。

### 4.2 services（部署目录）
- `services/dts-mlops/`（新增）：
  - `config/`
  - `third_party/`（把 `services/mlops/metro/third_party` 归并到这里）
  - `artifacts/`
  - `runtime/`

### 4.3 worklog（仅日志）
- 仅记录方案、任务、验证结果；不放可部署脚本。

## 5. 分阶段实施（建议）

### Phase P0：入口打通（1-2 天）
- 新增菜单节点 `/mlops`（admin seed + role defaults）。
- 平台前端识别 `/mlops` 为跨应用路径。
- compose 新增 `dts-mlops-ui` 占位服务，完成页面可达。
- 验证：点击菜单可稳定进入 `/mlops`。

### Phase P1：独立应用骨架（3-5 天）
- 建 `source/dts-mlops` + `source/dts-mlops-webapp` 最小闭环。
- API：`/mlops/api/health`、`/mlops/api/tasks`。
- 接入 forward-auth，落审计日志。
- 验证：登录态、角色、审计链路完整。

### Phase P2：算法服务化（5-10 天）
- 将 `source/dts-mlops/metro` 的训练/评分能力以服务接口暴露。
- 增加任务执行状态机（PENDING/RUNNING/SUCCEEDED/FAILED）。
- 产物入库 + 版本化（模型、阈值、报告）。
- 验证：可从 UI 发起一次完整训练并查看结果。

### Phase P3：Spark/Flink 生产化（迭代）
- Spark 批处理训练接入、Flink 流式评分接入。
- 阈值热更新、漂移监控、自动重训策略上线。
- 验证：端到端 SLA 与回放机制满足运维要求。

## 6. 对 platform 模块的具体改造点（清单）

- 菜单数据：
  - `source/dts-admin/src/main/resources/config/data/portal-menu-seed.json`
  - `source/dts-admin/src/main/resources/config/data/role-menu-defaults.json`
- 菜单 section 放行：
  - `source/dts-admin/src/main/java/com/yuzhi/dts/admin/service/PortalMenuService.java`
- 平台前端跨应用路径识别：
  - `source/dts-platform-webapp/src/utils/menuTree.ts`
  - `source/dts-platform-webapp/src/routes/components/router-link.tsx`
  - `source/dts-platform-webapp/src/pages/sys/login/index.tsx`
  - `source/dts-platform-webapp/src/pages/sys/login/login-form.tsx`
- 网关路由：
  - `docker-compose-app.yml`
  - `services/dts-proxy/dynamic/traefik-dynamic.yml`
- forward-auth 通用化：
  - `source/dts-platform/src/main/java/com/yuzhi/dts/platform/web/rest/ForwardAuthResource.java`

## 7. 风险与控制

- 风险1：菜单可见但点击 404
  - 控制：前端 `isExternalPath`、网关 path exclusion、UI router basename 三处同时改。
- 风险2：登录后回跳失败
  - 控制：将 login redirect 从 `/analytics` 特化改成“受控前缀白名单”（`/analytics`、`/mlops`）。
- 风险3：角色有菜单但 API 无权限
  - 控制：菜单权限与业务权限分层；API 始终二次校验 `X-DTS-*`。
- 风险4：脚本散落导致部署不可控
  - 控制：执行代码只放 `source/`，第三方依赖只放 `services/dts-mlops/third_party`。

## 8. 架构决策结论

- 采用“平台菜单入口 + 同域名 path-mount + 独立应用服务”的方案最稳妥。
- 先复用 analytics 的接入范式，再将 `source/dts-mlops/metro` 平滑服务化，是当前投入产出比最高路径。
- 平台需要做的是“最小侵入式增强”，不是把 mlops 再塞回平台单体。
