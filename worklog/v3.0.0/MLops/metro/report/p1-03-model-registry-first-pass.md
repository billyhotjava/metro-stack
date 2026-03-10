# P1-03 Model Registry First Pass (2026-02-20)

## 执行命令

```bash
bash source/dts-mlops/metro/scripts/run-p1-03-model-registry.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402 \
  worklog/v3.0.0/MLops/metro/raw/p1-01/20260220T192704/train
```

输出目录：

- `worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616`

## 输出产物

- 模型注册表：`worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/model-registry.json`
- 发布回滚摘要：`worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/registry-summary.json`
- 当前 prod 解析结果：`worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/resolved-prod.json`
- 模型列表：`worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/registry-list.json`

## 流程结果

- 注册模型数：`2`
- 审计记录数：`7`
- 流程：`register(v1) -> staging(v1) -> prod(v1) -> register(v2) -> staging(v2) -> prod(v2) -> rollback(v1)`
- 回滚后 prod 版本：`metro-lstm-ae-20260220T185402`

## 评分按版本拉取验证

执行命令（不显式传模型目录）：

```bash
MODEL_REGISTRY_FILE=worklog/v3.0.0/MLops/metro/raw/p1-03/20260220T193616/model-registry.json \
  bash source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh \
  worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930
```

验证产物：

- `worklog/v3.0.0/MLops/metro/raw/p1-02/20260220T193634/stream-summary.json`

结果：评分脚本已从 registry 解析 `prod` 模型并成功完成流式评分。
