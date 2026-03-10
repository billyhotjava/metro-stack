# P3-01 可解释性与根因候选输出

`status`: `done`
`priority`: `P3`

## 目标

为每次异常事件提供特征贡献说明和根因候选，提升运维可执行性。

## 范围

- 异常窗口 Top-K 特征贡献输出。
- 设备/子系统级根因候选规则。
- 解释结果与事件流水绑定。

## 子任务

1. 定义可解释输出字段与展示结构。
2. 实现贡献度计算与归因映射。
3. 建立误解释样本复核机制。
4. 输出运维可读解释模板。

## 验收标准

- 事件记录包含可读的 Top 特征与根因候选。
- 运维复核可复现解释生成过程。

## 风险与回滚

- 风险：解释稳定性不足导致使用者不信任。
- 回滚：降级为规则化解释并保留模型解释供专家复核。

## 已完成进展（2026-02-22）

- 已新增解释模块：`source/dts-mlops/metro/src/metro_mlops/integration/root_cause_explainer.py`
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p3-01-root-cause-v2.sh`
- 已完成事件级解释输出，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p3-01/20260222T180212/root-cause-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p3-01/20260222T180212/event-root-cause.csv`
