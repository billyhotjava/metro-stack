# P2-01 Threshold & False Positive Control First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p2-01-threshold-strategy.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930 \
  worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708`

## 关键产物

- 策略对比：`worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/strategy-comparison.csv`
- 选中策略：`worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/selected-strategy.json`
- 事件明细（含 Top 特征贡献）：`worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/selected-alert-events.csv`
- 异常分群：`worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/cluster-summary.csv`
- 实验摘要：`worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/threshold-lab-summary.json`

## 结果摘要

- 策略集合：`static_q0999` / `static_q0995` / `static_q099` / `dynamic_q0995_lb200`
- 选中策略：`static_q0999`
- 基线策略：`static_q0995`
- 告警窗口：`11 -> 6`（相对基线下降 `45.45%`）
- 事件数：`2 -> 1`
- 严重异常覆盖：`critical_coverage=1.0`
- 解释与分群：产出 `Top5` 特征贡献，聚合为 `1` 个主异常簇（`tcp:mqtt`）

## 观察

- 在保持严重异常覆盖不下降的前提下，当前阈值版本已显著降低运维噪声。
- 动态阈值（本轮参数）在该数据上覆盖不足（`critical_coverage=0.6667`），暂不推荐上线。
