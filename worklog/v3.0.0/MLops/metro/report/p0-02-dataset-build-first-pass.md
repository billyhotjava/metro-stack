# P0-02 Dataset Build First Pass (2026-02-20)

## 执行命令

```bash
PYTHONPATH=source/dts-mlops/metro/src /tmp/metro_p001_venv/bin/python -m metro_mlops.datasets.build_lstm_ae_dataset \
  --out-dir worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625 \
  --window-size 120 \
  --stride 20 \
  --train-ratio 0.8 \
  --max-missing-ratio 0.8
```

## 输出产物

- 特征矩阵：`worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/features.csv`
- 窗口索引：`worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/windows.jsonl`
- 数据摘要：`worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/dataset-summary.json`
- 特征清单：`worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/selected-features.txt`
- 运行日志：`worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T1625/run.log`

## 结果摘要

- 样本行数（按时间点）：`61475`
- 特征维度（union）：`160`
- 缺失率阈值（max missing ratio）：`0.8`
- 入选特征数：`145`
- 窗口参数：`window=120, stride=20`
- 总窗口数：`3068`
- 训练窗口：`2454`
- 验证窗口：`614`
- 时间范围：`2025-07-08T00:00:02` ~ `2025-07-08T17:10:18`

## 观察

- 特征列稀疏度差异较大，存在高缺失特征（>0.9）。
- 下一步需要在 `P0-02` 中加入“低信息/高缺失特征裁剪规则”，降低训练噪声。

## 复现入口

- 一键脚本：`source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`
