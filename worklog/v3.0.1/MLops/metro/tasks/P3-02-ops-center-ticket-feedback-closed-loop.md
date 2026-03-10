# P3-02 运维中心工单反馈闭环

`status`: `done`
`priority`: `P3`

## 目标

打通“异常事件 -> 工单 -> 处理结果 -> 标签回写”的闭环链路。

## 范围

- 事件到工单映射与状态同步。
- 工单处理结果标准化（误报/确认异常/待观察）。
- 标签回写训练集与阈值策略库。

## 子任务

1. 定义事件与工单接口契约。
2. 落地反馈结果回写机制。
3. 增加工单处理 SLA 与闭环率指标。
4. 形成闭环质量周报模板。

## 验收标准

- 事件可追踪到工单处理结果。
- 反馈结果可自动进入后续调参与训练流程。

## 风险与回滚

- 风险：人工反馈不及时导致闭环断裂。
- 回滚：设置超时自动状态并引入批量补录机制。

## 已完成进展（2026-02-22）

- 已新增闭环执行脚本：`source/dts-mlops/metro/scripts/run-p3-02-ops-feedback-loop-v2.sh`
- 已联通“事件 -> 工单 -> 标签回写”链路并生成闭环统计，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p3-02/20260222T180541/ops-center-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-02/20260222T180541/ticket-actions.jsonl`
  - `worklog/v3.0.1/MLops/metro/raw/p3-02/20260222T180541/feedback-loop-summary.json`
