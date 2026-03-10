# P3-06 滚动无标注调参

`status`: `done`
`priority`: `P3`

## 目标

将无标注调参从“单次优化”升级为“滚动聚合优化”，输出跨多次评分运行更稳定的参数。

## 范围

- 输入：最近 N 次 `p0-04` 评分目录
- 聚合：按参数组合计算跨运行均值与稳定性
- 输出：稳定最优参数与一键应用脚本

## 子任务

1. 新增滚动调参聚合模块。
2. 新增一键执行脚本，支持回看窗口与最小样本数约束。
3. 输出逐运行候选与聚合候选对比。
4. 产出稳定最优参数并验证可回放。

## 验收标准

- 可自动聚合多次运行并产出 `stable_recommended`。
- 可一键复用推荐参数重跑 `p0-04`。

## 风险与回滚

- 风险：历史运行样本数过少导致稳定性结论失真。
- 回滚：回退至 `P3-05` 单次调参模式。

## 已完成进展（2026-02-21）

- 已新增滚动调参模块：`source/dts-mlops/metro/src/metro_mlops/thresholds/rolling_no_label_tuning.py`。
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p3-06-rolling-no-label-tuning.sh`。
- 已完成首轮聚合调参：
  - `worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/rolling-tuning-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/aggregate-candidates.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/per-run-candidates.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p3-06/20260221T130240/apply-stable-config.sh`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-06-rolling-no-label-tuning-first-pass.md`。
