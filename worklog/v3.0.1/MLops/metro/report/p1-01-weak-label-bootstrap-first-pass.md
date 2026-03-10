# P1-01 弱监督标签引导首轮落地摘要

## 结论

- `P1-01` 已完成首轮落地，基于 `P0-04` 评分结果生成窗口级/事件级弱标签资产。
- 当前无人工反馈输入时，弱标签分布可用于下一步阈值策略和参数调优。

## 本次交付

- 模块：`source/dts-mlops/metro/src/metro_mlops/labels/bootstrap_weak_labels.py`
- 入口脚本：`source/dts-mlops/metro/scripts/run-p1-01-weak-label-bootstrap.sh`

## 产物证据

- `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-label-summary.json`
- `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-labels-window.csv`
- `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-labels-event.csv`

## 关键指标

- `window_count`: `614`
- `event_count`: `2`
- 标签分布：`positive=11`，`negative=368`，`unknown=235`
- `normal_score_cutoff(q=0.6)`: `0.18439588544`

## 对后续任务影响

- `P1-02` 阈值实验可直接消费弱标签统计，支持策略优选。
- `P1-05` 超参数搜索可引入弱标签作为评估目标之一。
