# P2-01 阈值策略与误报控制

`status`: `done`
`priority`: `P2`

## 目标

降低误报并提升告警有效性，减少运维噪声。

## 范围

- 阈值：静态分位数 + 动态滑动阈值
- 抑制：最小持续时长、连续窗口确认、冷却时间
- 解释：Top 特征贡献与异常分群

## 子任务

1. 建立多策略阈值实验框架。
2. 引入抖动抑制与事件合并机制。
3. 建立误报样本标注回流流程。
4. 周期性回顾阈值表现并自动调参。

## 验收标准

- 误报率较 P0 基线显著下降。
- 告警可解释信息可支撑一线处置。

## 风险与回滚

- 风险：阈值过严导致漏报。
- 回滚：保留上一阈值版本并支持快速切换。

## 已完成进展（2026-02-20）

- 已落地多策略阈值实验器：`source/dts-mlops/metro/src/metro_mlops/thresholds/threshold_experiment.py`。
- 已落地一键入口：`source/dts-mlops/metro/scripts/run-p2-01-threshold-strategy.sh`。
- 已落地策略对比、抖动抑制、事件合并、异常分群与 Top 特征解释输出：
  - `worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/strategy-comparison.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/selected-alert-events.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/cluster-summary.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p2-01/20260220T194708/threshold-lab-summary.json`
- 已完成首轮误报控制结果：
  - 选中策略：`static_q0999`
  - 告警窗口：`11 -> 6`（相对 `q0.995` 基线下降 `45.45%`）
  - 严重异常覆盖：`critical_coverage=1.0`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p2-01-threshold-fp-control-first-pass.md`。
