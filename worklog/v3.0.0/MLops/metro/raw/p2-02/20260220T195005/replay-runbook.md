# Replay Runbook (P2-02)

1. 输入事件流: `/opt/prod/dts-aistack/worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193634/stream-events.jsonl`
2. 可选输入分数流: `/opt/prod/dts-aistack/worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193634/stream-scores.jsonl`
3. 幂等键规则: sha1(model_version|threshold_version|start_window_id|end_window_id|start_time|end_time)
4. Replay 范围:
   - replay-start: `(full)`
   - replay-end: `(full)`
5. 验证项:
   - `idempotency_effective == true`
   - `replay_inserted == 0`
   - `score_latency_pass == true`
   - `replay_pass == true`
