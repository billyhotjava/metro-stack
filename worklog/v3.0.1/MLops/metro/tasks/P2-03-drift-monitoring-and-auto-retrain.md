# P2-03 漂移监控与自动重训

`status`: `done`
`priority`: `P2`

## 目标

构建数据漂移与分数漂移监控，触发自动重训与配置回放。

## 范围

- 输入分布漂移（PSI/KS）监控。
- 模型分数分布漂移与事件率漂移监控。
- 自动重训触发、审批与回放验证。

## 子任务

1. 定义漂移指标及触发阈值。
2. 接入重训流水线与版本登记。
3. 建立重训后回放验证门禁。
4. 输出月度漂移与重训审计报告。

## 验收标准

- 漂移发生时可自动触发重训流程。
- 重训结果通过门禁后才允许晋级。

## 风险与回滚

- 风险：频繁重训导致配置震荡。
- 回滚：启用最小重训间隔和稳态参数保护。

## 已完成进展（2026-02-22）

- 已新增漂移检测与重训触发模块：`source/dts-mlops/metro/src/metro_mlops/training/drift_monitor_retrain.py`
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p2-03-drift-retrain-v2.sh`
- 已完成首轮“漂移检测 + 自动重训”联调，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p2-03/20260222T180015/drift-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p2-03/20260222T180015/retrain/training-metrics.json`
