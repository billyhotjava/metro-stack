# Metro MLOps 任务清单（v3.0.0）

> 依据：`worklog/v3.0.0/MLops/metro/report/metro-lstm-ae-landing-checklist.md`
> 状态定义：`planned` / `in-progress` / `done` / `blocked`
> 优先级矩阵：`worklog/v3.0.0/MLops/metro/report/task-priority-matrix.md`

## 阶段总览

| 阶段 | 目标 | 状态 |
|---|---|---|
| P0 | LSTM-AE 最小闭环（离线可跑通） | done |
| P1 | Spark/Flink 执行化与模型治理 | done |
| P2 | 生产级稳态与治理闭环 | done |
| P3 | 产品化集成与多线路复制 | done |

当前执行看板：`worklog/v3.0.0/MLops/metro/tasks/status-board.md`

## 强制顺序

1. `P0-01-data-contract-and-quality-baseline.md`
2. `P0-02-feature-window-and-training-set-builder.md`
3. `P0-03-lstm-ae-offline-train-eval-baseline.md`
4. `P0-04-offline-scoring-alert-event-baseline.md`
5. `P1-01-spark-batch-training-pipeline.md`
6. `P1-02-flink-stream-scoring-pipeline.md`
7. `P1-03-model-registry-release-rollback.md`
8. `P1-04-airflow-orchestration-observability-closure.md`
9. `P2-01-threshold-strategy-and-false-positive-control.md`
10. `P2-02-reliability-sla-replay-idempotency.md`
11. `P2-03-security-compliance-audit-closure.md`
12. `P3-01-platform-ui-ops-center-integration.md`
13. `P3-02-multi-line-rollout-capacity-plan.md`
14. `P3-03-real-traffic-profile-capacity-recompute.md`
15. `P3-04-real-traffic-profile-auto-build.md`
16. `P3-05-no-label-auto-tuning.md`
17. `P3-06-rolling-no-label-tuning.md`
18. `P3-07-rolling-tuning-scheduler.md`

## 文件索引

- `P0-01-data-contract-and-quality-baseline.md`
- `P0-02-feature-window-and-training-set-builder.md`
- `P0-03-lstm-ae-offline-train-eval-baseline.md`
- `P0-04-offline-scoring-alert-event-baseline.md`
- `P1-01-spark-batch-training-pipeline.md`
- `P1-02-flink-stream-scoring-pipeline.md`
- `P1-03-model-registry-release-rollback.md`
- `P1-04-airflow-orchestration-observability-closure.md`
- `P2-01-threshold-strategy-and-false-positive-control.md`
- `P2-02-reliability-sla-replay-idempotency.md`
- `P2-03-security-compliance-audit-closure.md`
- `P3-01-platform-ui-ops-center-integration.md`
- `P3-02-multi-line-rollout-capacity-plan.md`
- `P3-03-real-traffic-profile-capacity-recompute.md`
- `P3-04-real-traffic-profile-auto-build.md`
- `P3-05-no-label-auto-tuning.md`
- `P3-06-rolling-no-label-tuning.md`
- `P3-07-rolling-tuning-scheduler.md`

## 管理规则

- 每个任务卡必须包含：范围、子任务、验收标准、风险与回滚。
- 每个任务完工后补：代码路径、测试命令、截图/日志证据。
- 未完成 P0 禁止进入 P1/P2/P3 的代码实施。
