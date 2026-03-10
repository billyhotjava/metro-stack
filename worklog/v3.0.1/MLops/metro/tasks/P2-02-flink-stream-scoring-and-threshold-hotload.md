# P2-02 Flink 流式评分与阈值热更新

`status`: `done`
`priority`: `P2`

## 目标

实现流式评分链路的稳定运行与阈值在线热更新能力。

## 范围

- 流窗口评分、状态管理、故障恢复。
- 阈值配置动态加载与版本追踪。
- 事件输出幂等和重复抑制。

## 子任务

1. 固化 Flink SQL/Python 作业模板。
2. 实现阈值配置中心读取与热更新逻辑。
3. 增加流评分质量监控（延迟、吞吐、丢包）。
4. 输出线上回放一致性报告。

## 验收标准

- 阈值更新无需停机且可追溯版本。
- 流式评分与离线回放结果保持可解释一致。

## 风险与回滚

- 风险：热更新引发状态不一致。
- 回滚：启用版本锁和冷切换策略。

## 已完成进展（2026-02-22）

- 已新增 v3.0.1 热更新脚本：`source/dts-mlops/metro/scripts/run-p2-02-flink-hotload-v2.sh`
- 已在流式评分中接入阈值配置文件热加载与版本追踪，核心实现：
  - `source/dts-mlops/metro/src/metro_mlops/flink/simulate_stream_scoring.py`
- 已完成热更新演练，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p2-02/20260222T180518/stream-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-02/20260222T180518/threshold-runtime.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-02/20260222T180518/hotload-update.log`
