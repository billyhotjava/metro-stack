# P1-02 阈值实验室首轮落地摘要

## 结论

- `P1-02` 已完成首轮策略实验，完成 `static / ewma / pot` 三策略比较。
- 在当前弱标签样本下，首轮推荐策略为 `static`。

## 本次交付

- 模块：`source/dts-mlops/metro/src/metro_mlops/thresholds/threshold_lab_v2.py`
- 脚本：`source/dts-mlops/metro/scripts/run-p1-02-threshold-lab.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/threshold-lab-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/strategy-comparison.csv`
- `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/selected-strategy.json`

## 关键结果

- 策略数量：`3`
- 推荐策略：`static`
- `selected_objective`: `0.7048591986970684`

## 对后续任务影响

- `P1-03` 事件聚合可基于 `selected-strategy.json` 的参数继续细化去抖规则。
- `P1-05` 参数搜索可把本实验结果作为初始点。
