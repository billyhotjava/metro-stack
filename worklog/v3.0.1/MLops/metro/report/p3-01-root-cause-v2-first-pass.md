# P3-01 根因解释与特征归因 v2 首轮摘要

## 结论

- `P3-01` 已完成首轮落地，异常事件可输出 Top-K 特征贡献与根因候选组。

## 本次交付

- 模块：`source/dts-mlops/metro/src/metro_mlops/integration/root_cause_explainer.py`
- 脚本：`source/dts-mlops/metro/scripts/run-p3-01-root-cause-v2.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p3-01/20260222T180212/root-cause-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p3-01/20260222T180212/event-root-cause.csv`

## 关键指标

- `event_count`: `1`
- `topk`: `5`
- `root_cause_group_counts`: `tcp=1`
