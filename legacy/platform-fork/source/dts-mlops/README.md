# dts-mlops API

`dts-mlops` 是独立的 MLOps 应用后端，负责：

- 暴露任务编排 API（P0-P3）
- 调用 `source/dts-mlops/metro/scripts` 任务脚本
- 提供任务执行状态、日志、阶段汇总
- 通过 `X-DTS-*` 头复用平台统一认证上下文

## 本地启动

```bash
bash source/dts-mlops/scripts/local-dev.sh
```

启动后：

- 健康检查：`GET /api/health`
- 基准看板：`GET /api/benchmark`
- 阶段看板：`GET /api/stages`
- 任务依赖图：`GET /api/pipeline/dependencies`
- 模型版本对比：`GET /api/models/versions`
- 告警趋势：`GET /api/alerts/trend`
- 任务列表：`GET /api/tasks`
- 任务证据：`GET /api/tasks/{task_id}/evidence`
- 启动任务：`POST /api/tasks/{task_id}/runs`
- 阶段执行：`POST /api/stages/{stage}/runs`
- 运行日志：`GET /api/runs/{run_id}/log`
- 运行产物：`GET /api/runs/{run_id}/artifacts`
- 取消运行：`POST /api/runs/{run_id}/cancel`

## 关键环境变量

- `DTS_MLOPS_REPO_ROOT`：仓库根目录
- `DTS_MLOPS_RUNTIME_DIR`：运行时状态目录
- `DTS_MLOPS_ALLOW_TASK_EXECUTION`：是否允许真实执行任务
- `DTS_MLOPS_REQUIRE_TRUSTED_HEADERS`：是否强制要求 `X-DTS-User`
- `DTS_MLOPS_READ_PERMISSIONS`：读权限集合（逗号分隔）
- `DTS_MLOPS_EXECUTE_PERMISSIONS`：执行权限集合（逗号分隔）
- `DTS_MLOPS_CANCEL_PERMISSIONS`：取消权限集合（逗号分隔）
