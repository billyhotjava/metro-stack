# Metro MLOps 任务清单（v3.0.1）

> 依据：`worklog/v3.0.1/MLops/metro/report/metro-industrial-mts-lstm-landing-checklist.md`
> 状态定义：`planned` / `in-progress` / `done` / `blocked`
> 优先级矩阵：`worklog/v3.0.1/MLops/metro/report/task-priority-matrix.md`

## 阶段总览

| 阶段 | 目标 | 状态 |
|---|---|---|
| P0 | 工业基线重构（数据+模型+无标注评估门禁） | done |
| P1 | 检测能力增强（弱监督+阈值+聚合+调参） | done |
| P2 | 平台生产化增强（Spark/Flink/漂移/治理） | done |
| P3 | 运维闭环与规模复制 | done |

当前执行看板：`worklog/v3.0.1/MLops/metro/tasks/status-board.md`

## 强制顺序

1. `P0-01-industrial-data-contract-v2.md`
2. `P0-02-six-file-fusion-and-window-dataset-v2.md`
3. `P0-03-lstm-ae-industrial-baseline-v2.md`
4. `P0-04-no-label-evaluation-and-startup-chain-gate.md`
5. `P1-01-weak-label-bootstrap-from-ops-signals.md`
6. `P1-02-threshold-lab-pot-ewma-hysteresis.md`
7. `P1-03-alert-denoise-and-event-aggregation-v2.md`
8. `P1-04-lstm-family-baseline-comparison.md`
9. `P1-05-hyperparameter-search-target-67-7.md`
10. `P2-01-spark-batch-feature-train-production-v2.md`
11. `P2-02-flink-stream-scoring-and-threshold-hotload.md`
12. `P2-03-drift-monitoring-and-auto-retrain.md`
13. `P2-04-model-registry-gate-gray-rollback-v2.md`
14. `P3-01-root-cause-explanation-and-feature-attribution.md`
15. `P3-02-ops-center-ticket-feedback-closed-loop.md`
16. `P3-03-multi-line-template-rollout-and-capacity-stress.md`
17. `P3-04-v3-0-1-acceptance-gate-and-test-standard.md`

## 文件索引

- `P0-01-industrial-data-contract-v2.md`
- `P0-02-six-file-fusion-and-window-dataset-v2.md`
- `P0-03-lstm-ae-industrial-baseline-v2.md`
- `P0-04-no-label-evaluation-and-startup-chain-gate.md`
- `P1-01-weak-label-bootstrap-from-ops-signals.md`
- `P1-02-threshold-lab-pot-ewma-hysteresis.md`
- `P1-03-alert-denoise-and-event-aggregation-v2.md`
- `P1-04-lstm-family-baseline-comparison.md`
- `P1-05-hyperparameter-search-target-67-7.md`
- `P2-01-spark-batch-feature-train-production-v2.md`
- `P2-02-flink-stream-scoring-and-threshold-hotload.md`
- `P2-03-drift-monitoring-and-auto-retrain.md`
- `P2-04-model-registry-gate-gray-rollback-v2.md`
- `P3-01-root-cause-explanation-and-feature-attribution.md`
- `P3-02-ops-center-ticket-feedback-closed-loop.md`
- `P3-03-multi-line-template-rollout-and-capacity-stress.md`
- `P3-04-v3-0-1-acceptance-gate-and-test-standard.md`

## 管理规则

- 每个任务卡必须包含：范围、子任务、验收标准、风险与回滚。
- 每个任务完工后补充：代码路径、测试命令、日志或截图证据。
- 未完成 P0 不进入 P1 代码实施；未完成 P1 不进入 P2 发布实施。
