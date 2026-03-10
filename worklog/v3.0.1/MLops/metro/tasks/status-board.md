# Metro MLOps 执行看板（v3.0.1）

## 状态总览

| Task | Stage | Status | Owner |
|---|---|---|---|
| `P0-01` | P0 | done | codex+billy |
| `P0-02` | P0 | done | codex+billy |
| `P0-03` | P0 | done | codex+billy |
| `P0-04` | P0 | done | codex+billy |
| `P1-01` | P1 | done | codex+billy |
| `P1-02` | P1 | done | codex+billy |
| `P1-03` | P1 | done | codex+billy |
| `P1-04` | P1 | done | codex+billy |
| `P1-05` | P1 | done | codex+billy |
| `P2-01` | P2 | done | codex+billy |
| `P2-02` | P2 | done | codex+billy |
| `P2-03` | P2 | done | codex+billy |
| `P2-04` | P2 | done | codex+billy |
| `P3-01` | P3 | done | codex+billy |
| `P3-02` | P3 | done | codex+billy |
| `P3-03` | P3 | done | codex+billy |
| `P3-04` | P3 | done | codex+billy |

## 更新规则

- 先更新任务卡状态，再更新本看板。
- 状态变更必须附日期与证据链接。

## 最新变更（2026-02-22）

- 初始化 `v3.0.1` 任务分解，全部任务状态设为 `planned`。
- `P0-01` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/contract-validation-20260222T161753.json`
- `P0-02` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136/dataset-summary.json`
- `P0-03` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p0-03/20260222T162315/training-metrics.json`
- `P0-04` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p0-04/20260222T164731/scoring-summary.json`
- `P1-01` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-label-summary.json`
- `P1-02` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/threshold-lab-summary.json`
- `P1-03` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p1-03/20260222T165416/denoise-summary.json`
- `P1-04` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p1-04/20260222T165643/family-comparison-summary.json`
- `P1-05` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/tuning-summary.json`
- `P2-01` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p2-01/20260222T170247/pipeline-summary.json`
- `P2-02` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p2-02/20260222T180518/stream-summary.json`
- `P2-03` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p2-03/20260222T180015/drift-summary.json`
- `P2-04` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p2-04/20260222T180111/registry-summary.json`
- `P3-01` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p3-01/20260222T180212/root-cause-summary.json`
- `P3-02` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p3-02/20260222T180541/feedback-loop-summary.json`
- `P3-03` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p3-03/20260222T180910/rollout-capacity-summary.json`
- `P3-04` -> `done`，证据：`worklog/v3.0.1/MLops/metro/raw/p3-04/20260222T180921/acceptance-gate-summary.json`

## 最新变更（2026-02-23）

- 平台接入落地：新增 `dts-mlops` 独立应用接入（`/mlops`），并打通 `platform` 菜单入口。
- 部署目录重构：第三方脚本迁移到 `services/dts-mlops/third_party/metro/`。
- 服务骨架落地：新增 `source/dts-mlops`（API）与 `source/dts-mlops-webapp`（UI），可通过 API 触发 P0-P3 脚本任务。
- 控制台增强：新增阶段批量执行、任务证据追溯、67.7 基准对齐看板与自动刷新。
- 指标增强：新增任务依赖图、模型版本对比、告警趋势三类 API 与 UI 展示。
- 稳定性增强：新增 MLOps 读/执行/取消权限控制、运行产物 API 与前端取消/产物查看能力；修复 `/mlops` 前缀下静态资源路径。
- 测试增强：新增 `services/dts-mlops/scripts/smoke-mlops-api.sh`，覆盖健康检查/鉴权/任务 dry-run/日志/产物/阶段 dry-run。
- 部署增强：`docker-compose-app.yml` 为 `dts-mlops` 与 `dts-mlops-webapp` 增加 healthcheck，并将 webapp 依赖改为 `service_healthy`。
- 验收增强：新增 `services/dts-mlops/scripts/e2e-platform-mlops-check.sh`，覆盖平台登录态下 `/mlops` 菜单、`forward-auth`、网关 API 端到端巡检。
- 工程化增强：`builds/dts-build.sh` 新增 `--verify-mlops`，可在构建后或独立执行平台->MLOps E2E 验收。
