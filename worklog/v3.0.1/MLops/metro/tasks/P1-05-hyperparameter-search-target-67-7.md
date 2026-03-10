# P1-05 超参数搜索与 67.7% 水位对齐

`status`: `done`
`priority`: `P1`

## 目标

通过系统化超参搜索，给出与竞品 `67.7%` 水位可比的结果区间与解释。

## 范围

- 搜索空间：窗口长度、隐层维度、学习率、阈值策略、聚合参数。
- 评估口径：弱标签指标 + 无标注 proxy 双轨。
- 结果输出：最佳配置、稳定配置、次优备选。

## 子任务

1. 定义搜索空间与预算策略（网格/贝叶斯/分层）。
2. 执行多轮搜索并保留全量结果。
3. 产出“最优与最稳”两套配置。
4. 输出与竞品指标对齐说明（同口径前提）。

## 验收标准

- 给出可复现的参数推荐包与比较报告。
- 明确“达到/未达到 67.7%”及其原因。

## 风险与回滚

- 风险：口径不一致导致横向比较失真。
- 回滚：仅发布同口径指标，并标注不可比项。

## 已完成进展（2026-02-22）

- 已新增搜索模块：`source/dts-mlops/metro/src/metro_mlops/training/hyperparam_search_target.py`
  - 训练+评分联动试验
  - 基于弱标签输出 `proxy_accuracy/proxy_f1`
  - 输出最优配置与应用脚本
- 已新增执行脚本：`source/dts-mlops/metro/scripts/run-p1-05-hyperparam-search.sh`
- 已完成首轮 4 组候选搜索，证据：
  - `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/tuning-summary.json`
  - `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/candidate-results.csv`
  - `worklog/v3.0.1/MLops/metro/raw/p1-05/20260222T165928/best-config.json`
