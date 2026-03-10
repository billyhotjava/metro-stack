# 数据治理层设计

## 1. 概述

数据治理层负责元数据管理、数据血缘、模型注册等功能。

## 2. 组件

| 组件 | 用途 |
|------|------|
| **OpenMetadata** | 数据资产目录、血缘追踪 |
| **MLflow** | 模型注册、实验追踪 |

## 3. OpenMetadata 集成

```yaml
# 已有组件，扩展 AI 资产类型
# - 知识库资产
# - 模型资产
# - 语料资产
```

## 4. MLflow 部署

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mlflow
  namespace: dts-aistack
spec:
  template:
    spec:
      containers:
      - name: mlflow
        image: mlflow/mlflow:2.10.0
        args:
        - server
        - --backend-store-uri=postgresql://mlflow:pass@postgresql:5432/mlflow
        - --default-artifact-root=s3://minio/mlflow
        - --host=0.0.0.0
```

## 5. 模型注册流程

```
训练完成 → MLflow 记录 → 评估 → 注册 → 部署到 vLLM
```

详见:
- [OpenMetadata 详细设计](./openmetadata.md)
- [MLflow 详细设计](./mlflow.md)
