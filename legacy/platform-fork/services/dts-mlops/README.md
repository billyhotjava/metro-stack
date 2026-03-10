# dts-mlops service assets

该目录用于部署态资产：

- `config/`：应用配置
- `runtime/`：任务运行状态与日志
- `artifacts/`：模型和评估产物
- `scripts/`：部署联调与 smoke 脚本
  - `smoke-mlops-api.sh`：MLOps API 基础巡检
  - `e2e-platform-mlops-check.sh`：平台登录态端到端巡检
- `third_party/`：第三方集成脚本（Spark/Flink/Airflow/Scheduler）
