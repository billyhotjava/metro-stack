# Metro MLOps（v3.0.1）

本目录用于沉淀“标准工业多变量时间序列异常检测（LSTM 路线）”的落地清单、任务拆解与实施证据。

## 目录

- 落地清单：`worklog/v3.0.1/MLops/metro/report/metro-industrial-mts-lstm-landing-checklist.md`
- 优先级矩阵：`worklog/v3.0.1/MLops/metro/report/task-priority-matrix.md`
- 独立应用架构方案：`worklog/v3.0.1/MLops/metro/report/dts-mlops-independent-app-architecture.md`
- P0-01 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p0-01-data-contract-v2-first-pass.md`
- P0-02 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p0-02-dataset-build-v2-first-pass.md`
- P0-03 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p0-03-training-v2-first-pass.md`
- P0-04 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p0-04-scoring-gate-v2-first-pass.md`
- P0 启动链路门禁：`worklog/v3.0.1/MLops/metro/report/p0-startup-chain-gate-checklist.md`
- P1-01 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p1-01-weak-label-bootstrap-first-pass.md`
- P1-02 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p1-02-threshold-lab-first-pass.md`
- P1-03 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p1-03-alert-denoise-first-pass.md`
- P1-04 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p1-04-lstm-family-comparison-first-pass.md`
- P1-05 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p1-05-hyperparam-search-first-pass.md`
- P2-01 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p2-01-spark-batch-v2-first-pass.md`
- P2-02 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p2-02-flink-hotload-v2-first-pass.md`
- P2-03 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p2-03-drift-retrain-v2-first-pass.md`
- P2-04 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p2-04-model-governance-v2-first-pass.md`
- P3-01 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p3-01-root-cause-v2-first-pass.md`
- P3-02 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p3-02-ops-feedback-loop-v2-first-pass.md`
- P3-03 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p3-03-rollout-capacity-v2-first-pass.md`
- P3-04 首轮摘要：`worklog/v3.0.1/MLops/metro/report/p3-04-acceptance-gate-v2-first-pass.md`
- 任务清单：`worklog/v3.0.1/MLops/metro/tasks/README.md`
- 任务看板：`worklog/v3.0.1/MLops/metro/tasks/status-board.md`
- 原始证据：`worklog/v3.0.1/MLops/metro/raw/`
- 历史脚本索引：`worklog/v3.0.1/MLops/metro/scripts/README.md`
- 实现代码目录：`source/dts-mlops/metro/`
- 独立应用后端：`source/dts-mlops/`
- 独立应用前端：`source/dts-mlops-webapp/`
- 第三方脚本目录：`services/dts-mlops/third_party/metro/`

## 说明

- 版本目标：从“可运行”升级到“标准工业多变量时序异常检测”能力。
- 数据基线：`/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708/` 下 6 个样例文件。
- 算法主线：LSTM-AE 为主模型，补充阈值策略、弱监督标注与稳态治理。
- 推进顺序：默认 `P0 -> P1 -> P2 -> P3`。
