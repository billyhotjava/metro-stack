# P3-04 Real Traffic Profile Auto Build First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p3-04-build-real-traffic-profile.sh
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920`

## 关键产物

- 真实画像：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/traffic-profile-real.json`
- 画像摘要：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/traffic-profile-summary.json`
- 线路统计：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/line-traffic-stats.csv`
- 重算摘要：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/capacity/rollout-capacity-summary.json`
- 线路容量：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/capacity/line-capacity-plan.json`
- 年度预算：`worklog/v3.0.0/MLops/metro/raw/p3-04/20260220T203920/capacity/annual-budget-estimate.json`

## 结果摘要

- 扫描文件数：`6`
- 识别线路：`1`（`shl9`）
- 画像参数（`shl9`）：
  - `base_wps=1.0`
  - `peak_multiplier=3.0`
- 容量重算结果：
  - `total_required_instances=1`
  - `annual_budget_estimate=8904 USD`

## 观察

- 当前目录仅识别到 `shl9` 数据，说明真实样本覆盖仍为单线路。
- 模块已具备多线路自动识别能力，后续只需补充 `info_<line>_*.xls` 文件即可自动扩展画像与预算。
