# P1-02 阈值实验室（POT + EWMA + Hysteresis）

`status`: `done`
`priority`: `P1`

## 目标

形成可复用的阈值策略实验框架，降低误报并保持召回稳定。

## 范围

- 静态分位阈值、POT 动态阈值、EWMA 平滑、滞回策略。
- 分线路、分时段、分设备的分层阈值能力。
- 输出策略比较结果和推荐配置。

## 子任务

1. 实现多阈值策略统一对比接口。
2. 建立策略评分指标（误报率、事件连续性、响应时延）。
3. 落地策略推荐与配置导出。
4. 形成阈值变更审计记录。

## 验收标准

- 可复现输出策略对比表和推荐参数。
- 推荐策略能在回放集上稳定改善误报表现。

## 风险与回滚

- 风险：阈值策略过拟合单日数据。
- 回滚：保留跨天稳态策略为默认配置。

## 已完成进展（2026-02-22）

- 已新增阈值实验模块：`source/dts-mlops/metro/src/metro_mlops/thresholds/threshold_lab_v2.py`
  - 支持 `static / ewma / pot` 三类策略
  - 支持滞回（hysteresis）与事件聚合
  - 支持消费 `P1-01` 弱标签进行策略评分
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p1-02-threshold-lab.sh`
- 已完成首轮策略实验，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/threshold-lab-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/strategy-comparison.csv`
  - `worklog/v3.0.1/MLops/metro/raw/p1-02/20260222T165250/selected-strategy.json`
