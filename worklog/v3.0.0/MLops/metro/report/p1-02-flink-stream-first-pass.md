# P1-02 Flink Stream Scoring First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930 \
  worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241`

## 输出产物

- 流式分数：`worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-scores.jsonl`
- 流式事件：`worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-events.jsonl`
- 流式摘要：`worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-summary.json`
- 运行日志：`worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/run.log`
- Flink SQL 模板：`source/dts-mlops/metro/src/metro_mlops/flink/sql/metro_stream_scoring_template.sql`

## 结果摘要

- 评分切分：`valid`
- 窗口总数：`614`
- 告警窗口：`11`
- 聚合事件数：`2`
- 阈值：`3.0262163174152383`
- 流式 p95 延迟：`0.9355344460345807 ms`
- 流式延迟 SLA（<= 60000ms）通过：`true`

## 观察

- 首轮已打通“流式窗口评分 -> 告警事件输出”链路，且可与 P0 离线告警窗口对账一致。
- 当前为 Flink 语义模拟器，后续可将同口径逻辑迁移到真实 Flink 作业并接入 Kafka Source/Sink。
