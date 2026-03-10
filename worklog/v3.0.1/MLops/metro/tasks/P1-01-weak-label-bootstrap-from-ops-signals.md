# P1-01 运维信号弱监督标签引导

`status`: `done`
`priority`: `P1`

## 目标

利用工单、历史告警、规则事件构建弱标签，支撑阈值与超参调优。

## 范围

- 标签来源：工单时间段、运维日志、人工确认事件。
- 标签级别：窗口级、事件级、线路级。
- 标签质量：冲突检测、置信度分层、可追溯来源。

## 子任务

1. 定义弱标签融合规则与优先级。
2. 生成 `weak-labels` 数据资产与元数据。
3. 建立标签冲突审计与人工复核入口。
4. 输出调参可用的评估切片集合。

## 验收标准

- 至少形成一套可用于离线评估的弱标签样本集。
- 每条标签可追溯到来源证据与置信等级。

## 风险与回滚

- 风险：弱标签噪声高导致调参方向错误。
- 回滚：采用高置信子集做主评估，低置信仅做参考。

## 已完成进展（2026-02-22）

- 已新增弱监督模块：`source/dts-mlops/metro/src/metro_mlops/labels/bootstrap_weak_labels.py`
  - 输出窗口级弱标签：`weak-labels-window.csv`
  - 输出事件级弱标签：`weak-labels-event.csv`
  - 输出标签统计摘要：`weak-label-summary.json`
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p1-01-weak-label-bootstrap.sh`
- 已完成首轮无反馈场景实跑，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-label-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-labels-window.csv`
  - `worklog/v3.0.1/MLops/metro/raw/p1-01/20260222T165006/weak-labels-event.csv`
