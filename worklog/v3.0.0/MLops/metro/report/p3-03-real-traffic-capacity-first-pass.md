# P3-03 Real Traffic Profile Capacity Recompute First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-03-real-traffic-capacity.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826`

## 关键产物

- 重算摘要：`worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-capacity-summary.json`
- 画像归一化：`worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/traffic-profile-normalized.json`
- 线路容量明细：`worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/line-capacity-plan.json`
- 预算估算：`worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/annual-budget-estimate.json`
- 发布模板与线路配置：
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-template.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-shl9.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-shl10.yaml`
  - `worklog/v3.0.0/MLops/metro/raw/p3-03/20260220T200826/rollout-shl11.yaml`

## 结果摘要

- 线路数：`3`（`shl9`、`shl10`、`shl11`）
- 线路级容量（实例）：
  - `shl9=3`
  - `shl10=4`
  - `shl11=2`
- 总实例：`9`
- 总 CPU：`18`
- 总内存：`36 GB`
- 年度预算估算：`12936 USD`

## 观察

- `P3-02` 的“统一基线”已升级为“线路画像驱动”，容量与预算可直接按线路下钻。
- 下一步建议对接真实历史流量统计口径，替换 demo 画像并固定月度重算流程。
