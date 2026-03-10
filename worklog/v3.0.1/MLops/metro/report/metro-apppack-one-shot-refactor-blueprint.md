# Metro AppPack 一次性重构蓝图

日期: 2026-03-09
状态: draft

## 1. 结论

`metro-stack` 不应继续作为 `DTS` 的整套平台分叉维护。

目标形态应改为:

- `dts-stack`: 平台内核 / 宿主 / 安装交付 / Pack Registry / Pack Catalog / 安全审计
- `metro-stack`: 面向地铁行业的独立 `AppPack` 仓库

本次重构按“一次性重构”处理，直接把 `metro-stack` 从“平台分叉 + 独立 MLOps 应用”收缩为“独立行业 Pack 仓库”。

## 2. DTS 与 AppPack 的边界

### 2.1 DTS 宿主负责

- 身份、授权、租户、HITL、审计、Trace、Pack Registry
- AppPack 安装、升级、卸载、回滚、Catalog 注册
- Ontology Runtime、Tool Registry、Remote Frontend Loader
- Bootstrap、Helm、GitOps、离线交付

### 2.2 Metro AppPack 负责

- 地铁行业 Ontology
- 地铁行业 Skills / RPC 后端
- 地铁行业 Remote Frontend
- 地铁行业 Prompt / 菜单 / 页面注册
- 地铁行业第三方运行脚本与算法实现

### 2.3 不允许继续混淆

- Pack 不再自带一整套 `dts-admin` / `dts-platform` / `dts-analytics`
- Pack 不再维护自己的“平台主入口”
- Pack 不再把运行产物写入 `worklog/`
- Pack 不再假设自己是宿主平台

## 3. 当前 metro-stack 的真实形态

当前 `metro-stack` 由三部分混在一起:

1. DTS 平台分叉:
   - `source/dts-admin`
   - `source/dts-platform`
   - `source/dts-analytics`
   - `source/dts-ingestion`
   - 对应 webapp / services / builds / deploy
2. 地铁 MLOps 独立应用:
   - `source/dts-mlops`
   - `source/dts-mlops-webapp`
3. 地铁行业算法与运行脚本:
   - `source/dts-mlops/metro`
   - `services/dts-mlops/third_party/metro`
   - `worklog/v3.0.1/MLops/metro`

其中真正有行业价值、值得保留的核心资产，主要集中在第 2、3 部分。

## 4. 资产分类

### 4.1 直接保留为 Pack 资产

- `source/dts-mlops/metro/src/metro_mlops/`
  - `contracts`
  - `datasets`
  - `models`
  - `training`
  - `scoring`
  - `labels`
  - `thresholds`
  - `registry`
  - `reliability`
  - `integration`
  - `rollout`
  - `acceptance`
- `source/dts-mlops/metro/config/`
- `source/dts-mlops/metro/requirements*.txt`
- `source/dts-mlops/metro/scripts/`
- `services/dts-mlops/third_party/metro/`
- `worklog/v3.0.1/MLops/metro/`
- `worklog/aistack/` 中与地铁领域模型、数据模型、知识图谱、流处理直接相关的文档

### 4.2 必须重写后再进入 Pack 的资产

- `source/dts-mlops/app/`
  - 现状是“独立运营控制台 API”
  - 目标应改为“Pack RPC Skill 服务 + 可选运维 API”
- `source/dts-mlops-webapp/`
  - 现状是静态独立站点
  - 目标应改为 DTS 宿主可运行时加载的 remote frontend
- `source/dts-mlops/metro/scripts/*.sh`
  - 现状大量硬编码 `worklog/v3.0.1/MLops/metro/raw`
  - 目标应改为读取统一 runtime 配置目录，不写 `worklog`

### 4.3 直接废弃或归档

- `source/dts-admin*`
- `source/dts-platform*`
- `source/dts-analytics*`
- `source/dts-common`
- `source/dts-ingestion`
- `source/jdl`
- `builds/dts-admin*`
- `builds/dts-platform*`
- `builds/dts-analytics*`
- `services/dts-admin`
- `services/dts-platform`
- `services/dts-analytics`
- `services/dts-pg`
- `services/dts-keycloak`
- `services/dts-proxy`
- `deploy/` 中整个平台部署内容

原则:

- `metro-stack` 重构后不再承担宿主平台职责
- 宿主相关目录要么删除，要么整体归档到 `archive/platform-fork/`

## 5. 重构后的目标仓库结构

建议保留仓库名 `metro-stack`，但将内容改为下面这种 Pack 仓库结构:

```text
metro-stack/
├── pack/
│   ├── pack-manifest.json
│   ├── ontology/
│   │   ├── object-types.json
│   │   ├── link-types.json
│   │   └── action-types.json
│   ├── config/
│   │   ├── menus.json
│   │   └── permissions.json
│   ├── prompts/
│   │   ├── persona.md
│   │   └── task-templates/
│   └── checksum.sha256
├── backend/
│   ├── requirements.txt
│   ├── src/
│   │   ├── metro_pack_service/
│   │   └── metro_mlops/
│   └── scripts/
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── index.tsx
│       └── pages/
├── runtime/
│   ├── config/
│   ├── third_party/
│   │   └── metro/
│   └── artifacts/
├── scripts/
│   ├── build-pack.sh
│   ├── build-backend.sh
│   └── build-frontend.sh
├── worklog/
└── docs/
```

关键点:

- `pack/` 是安装到 DTS 的正式 Pack 产物来源
- `backend/` 和 `frontend/` 是独立交付单元，不直接放进宿主源码
- `runtime/artifacts/` 取代旧 `worklog/.../raw`

## 6. 旧路径到新路径的映射

| 旧路径 | 新路径 | 说明 |
|---|---|---|
| `source/dts-mlops/metro/src/metro_mlops` | `backend/src/metro_mlops` | 保留算法主干 |
| `source/dts-mlops/metro/config` | `backend/config` + `pack/config` | 算法配置与 Pack 配置拆开 |
| `source/dts-mlops/app` | `backend/src/metro_pack_service` | 重写为 RPC Skill 服务 |
| `source/dts-mlops-webapp` | `frontend/` | 改为 remote frontend 工程 |
| `services/dts-mlops/third_party/metro` | `runtime/third_party/metro` | 保留外部作业适配 |
| `worklog/v3.0.1/MLops/metro/raw` | `runtime/artifacts/metro` | 运行产物迁出 worklog |

## 7. Metro AppPack v1 的能力范围

### 7.1 建议先交付的 RPC Skills

以现有 `metro_mlops` 模块为基础，收敛成以下 `v1` 技能:

1. `metro-contract-validate`
   - 对应 `contracts/validate_xls_contract.py`
2. `metro-dataset-build`
   - 对应 `datasets/build_lstm_ae_dataset.py`
3. `metro-model-train`
   - 对应 `training/train_lstm_ae.py`
4. `metro-alert-score`
   - 对应 `scoring/offline_score_alerts.py`
5. `metro-threshold-tune`
   - 对应 `thresholds/threshold_lab_v2.py` / `threshold_experiment.py`
6. `metro-drift-retrain`
   - 对应 `training/drift_monitor_retrain.py`
7. `metro-root-cause-explain`
   - 对应 `integration/root_cause_explainer.py`
8. `metro-ops-feedback-loop`
   - 对应 `integration/ops_center.py` + `labels/bootstrap_weak_labels.py`
9. `metro-rollout-capacity`
   - 对应 `rollout/capacity_plan.py`
10. `metro-acceptance-gate`
    - 对应 `acceptance/v3_acceptance_gate.py`

### 7.2 不建议在 v1 暴露为 Skill 的内容

- `P0 -> P3` 全阶段脚本编排本身
- 原独立应用的“任务列表 / 运行列表 / 证据看板”整套后端协议

这些更适合作为:

- Pack 内部运维 API
- 或后续 `Decision Task` / `Workflow` 模板

而不是直接把“脚本面板”原样迁移成 Skills。

## 8. Metro Ontology v1 草案

现有文档已足够提炼第一版本体:

### 8.1 Object Types

- `metro:line`
- `metro:station`
- `metro:device`
- `metro:fault-mode`
- `metro:anomaly-event`
- `metro:model-version`
- `metro:threshold-policy`
- `metro:training-job`
- `metro:ops-ticket`
- `metro:knowledge-chunk`

### 8.2 Link Types

- `metro:station-on-line`
- `metro:device-located-at-station`
- `metro:device-can-have-fault`
- `metro:event-on-device`
- `metro:event-matches-fault-mode`
- `metro:ticket-created-for-event`
- `metro:model-detects-event`
- `metro:knowledge-describes-fault`

### 8.3 Action Types

- `metro:validate-contract`
- `metro:build-dataset`
- `metro:train-model`
- `metro:score-alerts`
- `metro:tune-threshold`
- `metro:retrain-model`
- `metro:explain-root-cause`
- `metro:create-ticket`
- `metro:promote-model`
- `metro:rollback-model`
- `metro:capacity-plan`

## 9. Frontend 目标形态

当前 `dts-mlops-webapp` 只是 `/mlops` 独立站点。重构后应变成 DTS 宿主动态加载的 remote frontend。

### 9.1 v1 页面建议

- `MetroOpsDashboard`
- `MetroModelGovernancePage`
- `MetroAlertWorkbench`
- `MetroRolloutCapacityPage`

### 9.2 宿主路由建议

- `/expert/metro/dashboard`
- `/expert/metro/models`
- `/expert/metro/alerts`
- `/expert/metro/rollout`

### 9.3 manifest 前端声明

`pack-manifest.json` 需要声明:

- `remoteEntryUrl`
- `scope`
- `exposedModules`
- `sharedDeps`

不再保留“独立站点是唯一入口”的假设。

## 10. Backend 目标形态

### 10.1 需要保留的 API

- `POST /api/skill/execute`
- `GET /health`

这是 Pack 接入 DTS ToolRegistry 的最小契约。

### 10.2 可选保留的运维 API

若业务需要，可额外保留:

- `/api/ops/tasks`
- `/api/ops/runs`
- `/api/ops/artifacts`

但这些属于 Pack 内部管理面，不是 DTS Pack 契约本身。

### 10.3 必做重构

- 去掉对 `repo_root` 的硬绑定
- 去掉对 `worklog/v3.0.1/MLops/metro/raw` 的硬编码
- 去掉 `/tmp/metro_mlops_venv` 假设
- 将运行产物目录、模型目录、第三方作业目录全部改为配置驱动

## 11. 一次性重构实施顺序

### Step 1: 冻结分叉平台资产

- 保留当前分支作为历史快照
- 标记 `source/dts-admin*`、`source/dts-platform*` 等为待删除

### Step 2: 建立新的 Pack 目录骨架

- 新建 `pack/`
- 新建 `backend/`
- 新建 `frontend/`
- 新建 `runtime/`

### Step 3: 迁移算法与第三方运行资产

- 迁移 `metro_mlops` 代码到 `backend/src/metro_mlops`
- 迁移第三方脚本到 `runtime/third_party/metro`
- 将 `scripts/*.sh` 收口到新目录

### Step 4: 重写后端服务边界

- 以现有 `dts-mlops/app` 为基础
- 删除“平台独立任务控制台”假设
- 改造成“RPC Skill Adapter + 可选 Ops API”

### Step 5: 重写前端为 Remote Frontend

- 放弃现有纯静态 `app.js`
- 按 DTS `pack-frontend` 模板重建
- 导出 `PackDashboard` 等 remote module

### Step 6: 生成 Pack 契约文件

- `pack-manifest.json`
- `ontology/object-types.json`
- `ontology/link-types.json`
- `ontology/action-types.json`
- `config/menus.json`
- `config/permissions.json`

### Step 7: 替换运行产物路径

- `worklog/.../raw` -> `runtime/artifacts/...`
- 让 `worklog` 只保留设计、任务、验证记录

### Step 8: 删除平台分叉残留

- 删除或归档整个平台壳
- 确保仓库最终只剩 Pack 仓库所需内容

## 12. 验收标准

一次性重构完成后，应满足:

- `metro-stack` 不再包含 DTS 宿主平台源码
- 可独立构建 `pack-manifest.zip`
- 后端满足 DTS RPC Skill 契约
- 前端满足 DTS remote frontend 契约
- Pack 安装后可在 DTS Catalog 中出现
- DTS 宿主可加载 Metro 菜单、页面和技能
- Metro 运行产物不再写入 `worklog/`

## 13. 关键判断

这次重构的本质不是“把 metro-stack 改得更像 DTS”。

而是:

- 让 `metro-stack` 从“DTS 分叉产品”退化为“地铁行业能力仓库”
- 让 `dts-stack` 继续做宿主平台
- 让两者通过 `AppPack` 契约连接

也就是说，最终关系应当是:

`metro-stack` 是外部行业产品单元，`dts-stack` 是平台宿主。

这和当前 `worklog` 中 `AppPack Runtime Decoupling` 的方向一致，不需要继续维护一套地铁版 DTS 平台分叉。
