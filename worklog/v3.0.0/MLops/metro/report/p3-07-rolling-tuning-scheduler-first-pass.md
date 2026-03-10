# P3-07 Rolling Tuning Scheduler First Pass (2026-02-21)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-07-rolling-tuning-schedule.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925`

## 关键产物

- 调度摘要：`worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/schedule-summary.json`
- 滚动调参摘要：`worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/rolling-tuning-summary.json`
- 自动回放日志：`worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/apply-stable.log`
- 聚合候选：`worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/aggregate-candidates.csv`
- 稳定参数文件：
  - `source/dts-mlops/metro/config/thresholds/stable-threshold-config.json`
  - `source/dts-mlops/metro/config/thresholds/stable-threshold.env`

## 结果摘要

- 调度模式：`AUTO_APPLY=1`
- 聚合运行数：`4`
- 稳定推荐参数：
  - `THRESHOLD=2.827840869`
  - `MIN_EVENT_WINDOWS=2`
  - `MAX_GAP_WINDOWS=0`
- 自动回放成功，已产出新评分目录：`worklog/v3.0.0/MLops/metro/raw/p0-04/20260221T152926`

## 观察

- 当前参数在最近 4 次运行中保持稳定。
- 可直接把 `P3-07` 接入定时器，实现参数文件与回放结果的周期更新。
