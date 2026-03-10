# P2-02 Reliability, SLA, Replay & Idempotency First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p2-02-reliability-replay.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005`

## 关键产物

- 幂等摘要：`worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/replay-idempotency-summary.json`
- SLA 摘要：`worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/sla-metrics.json`
- 事件落库结果：`worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/sink-events.jsonl`
- Upsert 审计：`worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/sink-upsert-log.jsonl`
- Replay Runbook：`worklog/v3.0.0/MLops/metro/raw/p2-02/20260220T195005/replay-runbook.md`

## 结果摘要

- 输入事件数：`2`
- 初始写入尝试：`4`（重复写因子 `2`）
- 初始去重抑制：`2`
- Replay 输入：`2`
- Replay 新增写入：`0`
- Replay 去重抑制：`2`
- 幂等有效性：`true`
- 评分链路 p95 延迟：`0.9384457007399761 ms`（SLA `60000ms` 通过）
- Replay 耗时：`0.0133860157802701 ms`（SLA `60000ms` 通过）

## 观察

- 幂等键策略可稳定抑制重复写入，满足补算不重复落库要求。
- 当前 Replay 时延极低，后续在大批量历史补算场景需继续做限流与隔离队列验证。
