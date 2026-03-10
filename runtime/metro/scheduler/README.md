# Scheduler Templates

本目录存放滚动调参与自动回放的第三方调度模板（cron/systemd）。

- cron 模板：`services/dts-mlops/third_party/metro/scheduler/cron/metro-rolling-tuning.cron`
- systemd service：`services/dts-mlops/third_party/metro/scheduler/systemd/metro-rolling-tuning.service`
- systemd timer：`services/dts-mlops/third_party/metro/scheduler/systemd/metro-rolling-tuning.timer`

默认执行入口：

- `source/dts-mlops/metro/scripts/run-p3-07-rolling-tuning-schedule.sh`
