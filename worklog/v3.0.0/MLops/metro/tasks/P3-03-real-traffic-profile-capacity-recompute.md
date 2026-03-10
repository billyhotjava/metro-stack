# P3-03 真实流量画像容量重算

`status`: `done`
`priority`: `P3`

## 目标

将容量与预算从“统一基线假设”升级为“按线路流量画像”计算，支持真实扩容决策。

## 范围

- 输入：线路级流量画像（`base_wps`、`peak_multiplier`、资源分层）
- 输出：线路级容量计划、总资源汇总、年度预算
- 交付：模板画像、示例画像、一键重算脚本

## 子任务

1. 扩展容量规划模块支持 `traffic_profile` 输入。
2. 增加线路级容量明细输出（含总实例/CPU/内存汇总）。
3. 增加真实流量画像重算脚本与样例画像文件。
4. 完成首轮重算并沉淀证据与报告。

## 验收标准

- 容量结果可下钻到“每条线路”。
- 预算结果可由画像参数直接复算。

## 风险与回滚

- 风险：画像口径不统一导致估算偏差。
- 回滚：保留 `P3-02` 统一基线模式并行输出，逐步替换。

## 已完成进展（2026-02-20）

- 已扩展容量模块，支持线路画像输入：`source/dts-mlops/metro/src/metro_mlops/rollout/capacity_plan.py`。
- 已新增一键重算脚本：`source/dts-mlops/metro/scripts/run-p3-03-real-traffic-capacity.sh`。
- 已新增画像样例：
  - `source/dts-mlops/metro/data/test/rollout/traffic-profile-template.json`
  - `source/dts-mlops/metro/data/test/rollout/traffic-profile-metro-demo.json`
- 已完成首轮重算产出：
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/line-capacity-plan.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/annual-budget-estimate.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-capacity-summary.json`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-03-real-traffic-capacity-first-pass.md`。
