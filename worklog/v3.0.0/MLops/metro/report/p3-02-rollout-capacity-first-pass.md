# P3-02 Multi-line Rollout & Capacity Plan First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-02-rollout-capacity.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902`

## 关键产物

- 汇总摘要：`worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-capacity-summary.json`
- 通用发布模板：`worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-template.yaml`
- 线路发布配置：
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-shl9.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/rollout-shl10.yaml`
- 多线路验证：`worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/line-rollout-validation.json`
- 峰值压测报告：`worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/pressure-test-report.json`
- 年度预算估算：`worklog/v3.0.0/MLops/metro/raw/p3-02/20260220T195902/annual-budget-estimate.json`

## 结果摘要

- 复制部署线路数：`2`（`shl9`、`shl10`）
- 基线吞吐：`0.0496 windows/s`
- 流式延迟 p95：`0.938 ms`
- 压测倍率：`1x / 3x / 5x`
- 5 倍峰值所需实例：`1`
- 年度预算估算：`6504 USD`

## 观察

- 已形成“模板 + 线路参数”的标准化推广方式，可直接扩展至更多线路。
- 当前容量结果偏保守（现网样本吞吐较低）；后续接入真实峰值流量后应重跑预算评估。
