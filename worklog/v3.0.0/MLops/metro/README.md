# Metro MLOps（v3.0.0）

本目录用于沉淀“地铁信号系统可预测运维（LSTM-AE）”的落地清单、任务拆解与实施证据。

## 目录

- 落地清单：`worklog/v3.0.0/MLops/metro/report/metro-lstm-ae-landing-checklist.md`
- 优先级矩阵：`worklog/v3.0.0/MLops/metro/report/task-priority-matrix.md`
- P0-02 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p0-02-dataset-build-first-pass.md`
- P0-03 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p0-03-training-first-pass.md`
- P0-04 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p0-04-scoring-alert-first-pass.md`
- P1-01 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p1-01-spark-batch-first-pass.md`
- P1-02 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p1-02-flink-stream-first-pass.md`
- P1-03 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p1-03-model-registry-first-pass.md`
- P1-04 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p1-04-orchestration-observability-first-pass.md`
- P2-01 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p2-01-threshold-fp-control-first-pass.md`
- P2-02 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p2-02-reliability-sla-first-pass.md`
- P2-03 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p2-03-security-audit-first-pass.md`
- P3-01 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-01-ops-center-integration-first-pass.md`
- P3-02 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-02-rollout-capacity-first-pass.md`
- P3-03 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-03-real-traffic-capacity-first-pass.md`
- P3-04 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-04-real-traffic-profile-auto-build-first-pass.md`
- P3-05 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-05-no-label-auto-tuning-first-pass.md`
- P3-06 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-06-rolling-no-label-tuning-first-pass.md`
- P3-07 首轮摘要：`worklog/v3.0.0/MLops/metro/report/p3-07-rolling-tuning-scheduler-first-pass.md`
- 任务清单：`worklog/v3.0.0/MLops/metro/tasks/README.md`
- 任务看板：`worklog/v3.0.0/MLops/metro/tasks/status-board.md`
- 原始证据：`worklog/v3.0.0/MLops/metro/raw/`
- 自动化脚本（实现目录）：`source/dts-mlops/metro/scripts/`

## 说明

- 当前范围聚焦首个业务需求：地铁信号系统可预测运维。
- 数据输入基线：`/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708/` 下 6 个时段切分 `.xls` 文件。
- 推进顺序默认按 `P0 -> P1 -> P2 -> P3`。
