# P1-05 超参数搜索（67.7% 对齐）首轮摘要

## 结论

- `P1-05` 已完成首轮可执行搜索，输出了可复现候选结果与最佳配置。
- 首轮采用弱标签代理指标，需注意与竞品真实标签口径不可直接等价。

## 本次交付

- 模块：`source/dts-mlops/metro/src/metro_mlops/training/hyperparam_search_target.py`
- 脚本：`source/dts-mlops/metro/scripts/run-p1-05-hyperparam-search.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/tuning-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/candidate-results.csv`
- `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/best-config.json`

## 关键结果

- `trial_count`: `4`
- `success_count`: `4`
- `target_score`: `0.677`
- 首轮推荐：`hidden=32, latent=8, layers=1, bidirectional=false, lr=0.001`

## 风险说明

- 当前弱标签来自模型链路本身，存在“标签泄露”风险。
- 与竞品 `67.7%` 对齐需引入独立人工标注或工单确认集做复核。
