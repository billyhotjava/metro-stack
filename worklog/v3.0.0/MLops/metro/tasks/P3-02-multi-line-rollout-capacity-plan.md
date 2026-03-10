# P3-02 多线路推广与容量规划

`status`: `done`
`priority`: `P3`

## 目标

将单线路方案推广为可复制能力，并完成容量与成本规划。

## 范围

- 推广：多线路、多站点、多信号系统
- 资源：CPU/GPU/内存/存储/网络
- 成本：训练与在线评分成本基线

## 子任务

1. 抽象部署模板（参数化线路/系统配置）。
2. 完成至少 2 条线路复制部署验证。
3. 完成峰值压测与容量评估报告。
4. 形成年度资源预算建议。

## 验收标准

- 多线路上线流程标准化且可重复执行。
- 容量与成本数据可支撑预算决策。

## 风险与回滚

- 风险：线路差异导致模板失效。
- 回滚：保留线路特化配置层，模板与特化并存。

## 已完成进展（2026-02-20）

- 已落地多线路推广与容量预算模块：`source/dts-mlops/metro/src/metro_mlops/rollout/capacity_plan.py`。
- 已落地一键执行入口：`source/dts-mlops/metro/scripts/run-p3-02-rollout-capacity.sh`。
- 已完成至少 2 条线路复制配置验证（`shl9`、`shl10`）：
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-shl9.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-shl10.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/line-rollout-validation.json`
- 已完成峰值压测与容量评估：
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/pressure-test-report.json`
- 已完成年度预算建议输出：
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/annual-budget-estimate.json`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-02-rollout-capacity-first-pass.md`。
