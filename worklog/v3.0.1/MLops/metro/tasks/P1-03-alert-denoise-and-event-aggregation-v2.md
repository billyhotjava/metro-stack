# P1-03 告警去抖与事件聚合 v2

`status`: `done`
`priority`: `P1`

## 目标

减少告警风暴，输出可运维消费的事件级告警流。

## 范围

- 窗口告警合并、邻近事件融合、抖动抑制。
- 严重度分级（S1/S2/S3）与建议动作模板。
- 事件生命周期（开始/持续/恢复）标准化。

## 子任务

1. 定义事件聚合规则与状态机。
2. 实现去抖参数配置化与回放评估。
3. 输出事件级指标（事件数、平均持续时长、峰值密度）。
4. 建立事件输出契约供运维中心接入。

## 验收标准

- 事件数量较窗口告警显著收敛，且异常连续段不丢失。
- 输出结构满足工单系统对接要求。

## 风险与回滚

- 风险：过度聚合导致关键短时异常被吞没。
- 回滚：关键点位保留“直通告警”白名单。

## 已完成进展（2026-02-22）

- 已新增去抖聚合模块：`source/dts-mlops/metro/src/metro_mlops/scoring/alert_denoise_v2.py`
  - 支持事件间隔合并（`merge_gap_seconds`）
  - 支持按小时限流抑制（`max_events_per_hour`）
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p1-03-alert-denoise.sh`
- 已完成首轮去抖实跑，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p1-03/20260222T165416/denoise-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p1-03/20260222T165416/denoised-events.csv`
