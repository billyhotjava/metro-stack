# P3-07 滚动调参调度化

`status`: `done`
`priority`: `P3`

## 目标

将滚动无标注调参升级为可持续调度作业，自动产出稳定参数并回放验证。

## 范围

- 调度执行：锁机制、防并发、周期执行入口
- 结果沉淀：latest 指针、运行快照、稳定参数落盘
- 模板：cron 与 systemd 集成模板

## 子任务

1. 新增调度脚本，串联 `P3-06` 与自动回放。
2. 输出稳定参数到 `source/dts-mlops/metro/config/thresholds/`。
3. 增加调度模板（cron/systemd）。
4. 完成首轮调度实跑并保留证据。

## 验收标准

- 调度脚本可重复运行且并发安全。
- 每次运行后可更新稳定参数文件与最新证据链接。

## 风险与回滚

- 风险：调度重叠导致重复回放与资源争用。
- 回滚：启用文件锁并可设置 `AUTO_APPLY=0` 仅做参数计算。

## 已完成进展（2026-02-21）

- 已新增调度脚本：`source/dts-mlops/metro/scripts/run-p3-07-rolling-tuning-schedule.sh`。
- 已新增稳定参数落盘：
  - `source/dts-mlops/metro/config/thresholds/stable-threshold-config.json`
  - `source/dts-mlops/metro/config/thresholds/stable-threshold.env`
- 已新增调度模板：
  - `services/mlops/metro/third_party/scheduler/cron/metro-rolling-tuning.cron`
  - `services/mlops/metro/third_party/scheduler/systemd/metro-rolling-tuning.service`
  - `services/mlops/metro/third_party/scheduler/systemd/metro-rolling-tuning.timer`
- 已完成首轮调度实跑：
  - `worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/schedule-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/rolling-tuning-summary.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-07/20260221T152925/apply-stable.log`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-07-rolling-tuning-scheduler-first-pass.md`。
