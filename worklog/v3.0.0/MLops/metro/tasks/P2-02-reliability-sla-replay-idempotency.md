# P2-02 可靠性与 SLA（补算/幂等）

`status`: `done`
`priority`: `P2`

## 目标

保障模型链路在生产环境的稳定性与可恢复性。

## 范围

- SLA：训练时效、评分时延、告警送达
- 可靠性：重试、幂等、断点续跑、补算
- 演练：故障注入与恢复演练

## 子任务

1. 定义核心 SLA 指标与告警阈值。
2. 实现评分与事件写入幂等键。
3. 实现历史时间段补算流程。
4. 制定故障演练 Runbook 并完成演练。

## 验收标准

- 关键链路 SLA 可被持续监控。
- 故障后可按 Runbook 在目标时间内恢复。

## 风险与回滚

- 风险：补算冲击在线链路。
- 回滚：补算与在线隔离队列，必要时限流降级。

## 已完成进展（2026-02-20）

- 已落地可靠性与补算幂等模块：`source/dts-mlops/metro/src/metro_mlops/reliability/replay_idempotency.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p2-02-reliability-replay.sh`。
- 已完成首轮幂等与补算验证：
  - `worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/replay-idempotency-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/sla-metrics.json`
  - `worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/sink-upsert-log.jsonl`
- 已输出补算 Runbook：
  - `worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/replay-runbook.md`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p2-02-reliability-sla-first-pass.md`。
