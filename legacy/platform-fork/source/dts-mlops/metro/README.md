# Metro MLOps

地铁信号系统可预测运维的实现模块。

## 依赖说明

- 默认使用 CPU 版本 PyTorch（`torch==2.10.0+cpu`），避免在通用环境中拉取 CUDA 依赖。
- GPU 依赖文件：`source/dts-mlops/metro/requirements-gpu.txt`。
- 本地构建 CPU 镜像（默认）：
  `docker build -t dts-mlops:cpu -f builds/dts-mlops/Dockerfile .`
- 本地构建 GPU 镜像：
  `docker build --build-arg METRO_REQUIREMENTS_FILE=requirements-gpu.txt -t dts-mlops:gpu -f builds/dts-mlops/Dockerfile .`
- 通过统一构建脚本切换：
  `DTS_MLOPS_METRO_REQUIREMENTS_FILE=requirements-gpu.txt bash builds/dts-build.sh --image dts-mlops`

## 目录结构

- `src/metro_mlops/contracts/`：数据契约校验逻辑
- `src/metro_mlops/datasets/`：训练样本构建逻辑
- `src/metro_mlops/models/`：LSTM-AE 模型定义
- `src/metro_mlops/training/`：离线训练与评估逻辑
- `src/metro_mlops/scoring/`：离线评分与告警聚合逻辑
- `src/metro_mlops/labels/`：弱监督标签引导与标签资产构建
- `src/metro_mlops/spark/`：Spark 批处理样本构建与分层落地
- `src/metro_mlops/flink/`：流式评分模拟与 Flink SQL 模板
- `src/metro_mlops/registry/`：模型注册、发布与回滚治理
- `src/metro_mlops/orchestration/`：端到端编排与可观测输出
- `src/metro_mlops/thresholds/`：阈值策略实验与误报控制
- `src/metro_mlops/reliability/`：SLA、补算、幂等能力基线
- `src/metro_mlops/security/`：安全合规与审计闭环
- `src/metro_mlops/integration/`：平台 UI/运维中心集成载荷
- `src/metro_mlops/rollout/`：多线路推广、容量压测与预算估算
- `src/metro_mlops/acceptance/`：版本验收门禁与发布建议
- `config/contracts/`：数据契约版本与 JSON Schema
- `config/thresholds/`：稳定阈值参数（自动调参输出）
- `scripts/`：可执行入口脚本
- `data/test/`：测试数据与样例产物

## 快速执行

- 契约校验：`bash source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`
- 样本构建：`bash source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`
- LSTM-AE 训练：`bash source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`
- 离线评分告警：`bash source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh`
- 弱监督标签引导：`bash source/dts-mlops/metro/scripts/run-p1-01-weak-label-bootstrap.sh`
- 阈值实验室（POT/EWMA/Hys）：`bash source/dts-mlops/metro/scripts/run-p1-02-threshold-lab.sh`
- 告警去抖与聚合 v2：`bash source/dts-mlops/metro/scripts/run-p1-03-alert-denoise.sh`
- LSTM 家族对比：`bash source/dts-mlops/metro/scripts/run-p1-04-lstm-family-compare.sh`
- 超参数搜索（67.7 对齐）：`bash source/dts-mlops/metro/scripts/run-p1-05-hyperparam-search.sh`
- Spark 批处理生产化 v2：`bash source/dts-mlops/metro/scripts/run-p2-01-spark-batch-v2.sh`
- Flink 阈值热更新 v2：`bash source/dts-mlops/metro/scripts/run-p2-02-flink-hotload-v2.sh`
- 漂移监控与自动重训 v2：`bash source/dts-mlops/metro/scripts/run-p2-03-drift-retrain-v2.sh`
- 模型治理门禁 v2：`bash source/dts-mlops/metro/scripts/run-p2-04-model-governance-v2.sh`
- Spark 批处理训练管道：`bash source/dts-mlops/metro/scripts/run-p1-01-spark-batch-training.sh`
- Flink 流式评分基线：`bash source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh`
- 模型注册发布回滚：`bash source/dts-mlops/metro/scripts/run-p1-03-model-registry.sh`
- 编排与可观测闭环：`bash source/dts-mlops/metro/scripts/run-p1-04-orchestration.sh`
- 阈值策略与误报控制：`bash source/dts-mlops/metro/scripts/run-p2-01-threshold-strategy.sh`
- 可靠性与补算幂等：`bash source/dts-mlops/metro/scripts/run-p2-02-reliability-replay.sh`
- 安全合规审计闭环：`bash source/dts-mlops/metro/scripts/run-p2-03-security-audit.sh`
- 平台运维中心集成：`bash source/dts-mlops/metro/scripts/run-p3-01-ops-center-integration.sh`
- 根因解释 v2：`bash source/dts-mlops/metro/scripts/run-p3-01-root-cause-v2.sh`
- 工单反馈闭环 v2：`bash source/dts-mlops/metro/scripts/run-p3-02-ops-feedback-loop-v2.sh`
- 多线路容量压测 v2：`bash source/dts-mlops/metro/scripts/run-p3-03-rollout-capacity-v2.sh`
- v3.0.1 验收门禁：`bash source/dts-mlops/metro/scripts/run-p3-04-acceptance-gate-v2.sh`
- 多线路推广与容量规划：`bash source/dts-mlops/metro/scripts/run-p3-02-rollout-capacity.sh`
- 真实流量画像容量重算：`bash source/dts-mlops/metro/scripts/run-p3-03-real-traffic-capacity.sh`
- 真实流量画像自动构建与重算：`bash source/dts-mlops/metro/scripts/run-p3-04-build-real-traffic-profile.sh`
- 无标注自动调参：`bash source/dts-mlops/metro/scripts/run-p3-05-no-label-tuning.sh`
- 滚动无标注调参：`bash source/dts-mlops/metro/scripts/run-p3-06-rolling-no-label-tuning.sh`
- 滚动调参调度执行：`bash source/dts-mlops/metro/scripts/run-p3-07-rolling-tuning-schedule.sh`
