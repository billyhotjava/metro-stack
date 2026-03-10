# P3-01 平台 UI 与运维中心集成

`status`: `done`
`priority`: `P3`

## 目标

将模型状态与异常告警纳入统一运维中心，形成可操作界面。

## 范围

- 页面：任务运维中心/模型监控视图
- 数据：模型版本、评分健康、异常事件、处置状态
- 交互：筛选、追溯、确认、转工单

## 子任务

1. 设计运维中心模型监控页面与 API。
2. 接入异常事件趋势与明细。
3. 接入模型版本切换与回滚操作入口。
4. 打通告警到工单/处置记录闭环。

## 验收标准

- 运维人员可在一个页面完成“发现-定位-处置-追溯”。
- 页面数据与后端事件表一致。

## 风险与回滚

- 风险：页面负载高导致体验下降。
- 回滚：按时间分片加载与明细懒加载。

## 已完成进展（2026-02-20）

- 已落地平台集成载荷生成模块：`source/dts-mlops/metro/src/metro_mlops/integration/ops_center.py`。
- 已落地一键入口（含确认与转工单动作演示）：`source/dts-mlops/metro/scripts/run-p3-01-ops-center-integration.sh`。
- 已产出运维中心 API 合同与载荷：
  - `worklog/v3.0.0/MLops/metro/raw/p3-01/20260220T195600/ops-center-api-contract.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-01/20260220T195600/ops-center-dashboard-initial.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-01/20260220T195600/ops-center-dashboard-final.json`
- 已打通“确认 -> 转工单”状态流转与审计：
  - `worklog/v3.0.0/MLops/metro/raw/p3-01/20260220T195600/ops-center-state.json`
  - `worklog/v3.0.0/MLops/metro/raw/p3-01/20260220T195600/ticket-actions.jsonl`
- 已补充实施摘要：`worklog/v3.0.0/MLops/metro/report/p3-01-ops-center-integration-first-pass.md`。
