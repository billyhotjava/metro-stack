# P3-03 多线路模板化推广与容量压测

`status`: `done`
`priority`: `P3`

## 目标

将方案模板化推广到多线路，并验证算力容量与成本边界。

## 范围

- 线路模板参数化（点位映射、阈值策略、发布策略）。
- 峰值吞吐压测、延迟压测、成本测算。
- 线路上线准入检查清单。

## 子任务

1. 提炼线路部署模板与参数文件。
2. 执行典型线路压测并输出瓶颈报告。
3. 形成年化资源与预算估算。
4. 输出多线路 rollout runbook。

## 验收标准

- 至少两条线路完成模板化演练。
- 输出可执行的容量计划与预算建议。

## 风险与回滚

- 风险：不同线路数据分布差异过大。
- 回滚：按线路分层维护参数模板与灰度节奏。

## 已完成进展（2026-02-22）

- 已新增 v3.0.1 多线路容量脚本：`source/dts-mlops/metro/scripts/run-p3-03-rollout-capacity-v2.sh`
- 已完成基于真实样例数据的流量画像构建、模板扩展与容量预算测算，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p3-03/20260222T180910/rollout-capacity-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-03/20260222T180910/line-rollout-validation.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-03/20260222T180910/annual-budget-estimate.json`
