# P1-02 Flink 流式评分管道

`status`: `done`
`priority`: `P1`

## 目标

构建实时评分链路，实现分钟级异常发现。

## 范围

- 流输入：信号采样流（后续可接 Kafka）
- 处理：窗口聚合、特征变换、在线评分
- 输出：实时异常事件流与落库

## 子任务

1. 定义流式输入消息契约与 watermark 策略。
2. 实现 Flink 窗口特征处理算子。
3. 实现在线模型加载与评分算子。
4. 实现事件输出与告警触发接口。

## 验收标准

- 流式评分端到端延迟满足目标（初版 <= 1 分钟）。
- 告警事件可与离线评分对账。

## 风险与回滚

- 风险：乱序/迟到数据导致告警偏移。
- 回滚：先采用处理时间窗口，再逐步切换事件时间。

## 已完成进展（2026-02-20）

- 已落地流式评分模拟器：`source/dts-mlops/metro/src/metro_mlops/flink/simulate_stream_scoring.py`。
- 已落地 Flink SQL 模板：`source/dts-mlops/metro/src/metro_mlops/flink/sql/metro_stream_scoring_template.sql`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh`。
- 已落地第三方提交脚本模板：`services/mlops/metro/third_party/flink/submit-metro-stream-job.sh`。
- 已完成首轮流式评分验证：
  - `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-scores.jsonl`
  - `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193241/stream-events.jsonl`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p1-02-flink-stream-first-pass.md`。
