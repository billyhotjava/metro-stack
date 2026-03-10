# P3-05 无标注自动调参基线

`status`: `done`
`priority`: `P3`

## 目标

在无真值标签前提下，自动搜索阈值与事件聚合参数，输出可直接落地的推荐配置。

## 范围

- 输入：`p0-04` 的窗口分数与评分摘要
- 搜索：`threshold_quantile`、`min_event_windows`、`max_gap_windows`
- 输出：候选对比、最佳参数、一键应用脚本

## 子任务

1. 新增无标注调参模块（网格搜索 + 目标函数排序）。
2. 新增一键执行脚本（自动读取最新评分目录）。
3. 输出 `candidate-results.csv`、`best-config.json`、`apply-best-config.sh`。
4. 完成首轮调参并固化推荐参数。

## 验收标准

- 可自动产出可执行的最佳参数建议。
- 推荐参数可直接复用到 `run-p0-04-offline-score-alerts.sh`。

## 风险与回滚

- 风险：无标注目标函数与真实业务偏好存在偏差。
- 回滚：保留手工阈值配置，按运维反馈覆盖自动建议。

## 已完成进展（2026-02-21）

- 已新增无标注调参模块：`source/dts-mlops/metro/src/metro_mlops/thresholds/no_label_tuning.py`。
- 已新增一键执行脚本：`source/dts-mlops/metro/scripts/run-p3-05-no-label-tuning.sh`。
- 已完成首轮调参：
  - `worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/tuning-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/candidate-results.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/best-config.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-05/20260221T125802/apply-best-config.sh`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-05-no-label-auto-tuning-first-pass.md`。
