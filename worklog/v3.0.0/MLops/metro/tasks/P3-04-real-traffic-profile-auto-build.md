# P3-04 真实流量画像自动构建与重算

`status`: `done`
`priority`: `P3`

## 目标

将“真实线路流量画像”自动化，支持从原始 `.xls` 数据一键生成画像并联动容量重算。

## 范围

- 输入：`/data/work/yzcloud/project/2026/TestLLM/Req/data_20250708/*.xls`
- 画像：线路级 `base_wps` / `peak_multiplier` / 资源分层
- 联动：自动调用容量规划生成预算与实例建议

## 子任务

1. 新增真实流量画像构建模块（按线路提取时间点吞吐统计）。
2. 新增一键执行脚本（画像构建 + 容量重算）。
3. 输出线路级统计 CSV 与画像 JSON。
4. 形成首轮执行证据与报告。

## 验收标准

- 可自动从 `.xls` 生成可消费的 `traffic-profile-real.json`。
- 可直接驱动 `capacity_plan` 输出实例与预算建议。

## 风险与回滚

- 风险：现有样本仅覆盖部分线路，导致画像覆盖不足。
- 回滚：保留手工画像（`P3-03`）模式并行执行。

## 已完成进展（2026-02-20）

- 已新增真实画像构建模块：`source/dts-mlops/metro/src/metro_mlops/rollout/build_traffic_profile.py`。
- 已新增一键执行脚本：`source/dts-mlops/metro/scripts/run-p3-04-build-real-traffic-profile.sh`。
- 已完成首轮执行：
  - `worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/traffic-profile-real.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/line-traffic-stats.csv`
  - `worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/capacity/rollout-capacity-summary.json`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-04-real-traffic-profile-auto-build-first-pass.md`。
