# P3-04 v3.0.1 验收门禁与测试通过标准

`status`: `done`
`priority`: `P3`

## 目标

固化 v3.0.1 的统一验收标准，明确“何时可上线、何时必须回滚”。

## 范围

- 离线测试：数据、训练、评分、事件、解释、稳定性。
- 在线测试：吞吐、时延、重复率、可用性、恢复时间。
- 发布门禁：指标阈值、证据清单、回滚触发条件。

## 子任务

1. 建立分层测试用例矩阵（功能/性能/稳态/安全）。
2. 固化通过标准和阻塞标准。
3. 建立发布前检查与发布后观察窗口流程。
4. 输出标准化验收报告模板。

## 验收标准

- 每次发布均可产出结构化验收报告。
- 未达标项能自动触发阻塞或回滚建议。

## 风险与回滚

- 风险：门禁过严影响发布节奏。
- 回滚：按风险等级设置“硬门禁+软门禁”双层机制。

## 已完成进展（2026-02-22）

- 已新增验收门禁模块：`source/dts-mlops/metro/src/metro_mlops/acceptance/v3_acceptance_gate.py`
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p3-04-acceptance-gate-v2.sh`
- 已新增平台登录态 E2E 巡检脚本：`services/dts-mlops/scripts/e2e-platform-mlops-check.sh`
  - 覆盖登录、菜单 `/mlops` 可见性、`forward-auth` 头透传、网关 `/mlops/api` 可达
- 已接入构建链路可选验收：`builds/dts-build.sh --verify-mlops`
  - 支持独立巡检或构建后自动巡检
- 已产出结构化验收清单与结论，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p3-04/20260222T180921/acceptance-gate-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-04/20260222T180921/acceptance-gate-checklist.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-04/20260222T180921/acceptance-gate-report.md`
