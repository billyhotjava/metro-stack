# MinIO 详细设计

## 1. 概述

MinIO 作为平台的对象存储，存储 Iceberg 数据文件、原始文档、模型文件、训练数据集等。

## 2. 部署配置

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: minio
  namespace: dts-aistack
spec:
  serviceName: minio
  replicas: 4
  selector:
    matchLabels:
      app: minio
  template:
    metadata:
      labels:
        app: minio
    spec:
      containers:
      - name: minio
        image: minio/minio:RELEASE.2024-01-29
        args:
        - server
        - http://minio-{0...3}.minio.dts-aistack.svc.cluster.local/data
        - --console-address
        - ":9001"
        env:
        - name: MINIO_ROOT_USER
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: access-key
        - name: MINIO_ROOT_PASSWORD
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: secret-key
        ports:
        - containerPort: 9000
        - containerPort: 9001
        volumeMounts:
        - name: data
          mountPath: /data
        resources:
          requests:
            memory: "2Gi"
            cpu: "500m"
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      storageClassName: fast-ssd
      resources:
        requests:
          storage: 500Gi
```

## 3. Bucket 规划

| Bucket | 用途 | 保留策略 |
|--------|------|----------|
| `lakehouse` | Iceberg 数据文件 | 按表 TTL |
| `documents` | 原始文档 (PDF/Word) | 永久 |
| `models` | 模型文件 (.pth, .onnx) | 版本保留 |
| `datasets` | 训练数据集 | 版本保留 |
| `checkpoints` | Flink/Ray 检查点 | 7天 |
| `logs` | 应用日志备份 | 30天 |

## 4. 初始化脚本

```bash
#!/bin/bash
# init-buckets.sh
mc alias set myminio http://minio:9000 $MINIO_ACCESS_KEY $MINIO_SECRET_KEY

# 创建 Buckets
mc mb --ignore-existing myminio/lakehouse
mc mb --ignore-existing myminio/documents
mc mb --ignore-existing myminio/models
mc mb --ignore-existing myminio/datasets
mc mb --ignore-existing myminio/checkpoints
mc mb --ignore-existing myminio/logs

# 设置生命周期策略
mc ilm set --expiry-days 7 myminio/checkpoints
mc ilm set --expiry-days 30 myminio/logs

# 设置版本控制
mc version enable myminio/models
mc version enable myminio/datasets
```

## 5. 访问配置

```python
# S3 客户端配置
import boto3

s3_client = boto3.client(
    's3',
    endpoint_url='http://minio:9000',
    aws_access_key_id='access_key',
    aws_secret_access_key='secret_key',
    config=boto3.session.Config(signature_version='s3v4')
)

# 上传文件
s3_client.upload_file('model.pth', 'models', 'v1.0/model.pth')

# 下载文件
s3_client.download_file('models', 'v1.0/model.pth', 'local_model.pth')
```

## 6. 监控

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| minio_disk_storage_used_bytes | 磁盘使用 | > 80% |
| minio_bucket_usage_total_bytes | Bucket 大小 | 按需 |
| minio_s3_requests_total | 请求数 | - |
| minio_s3_errors_total | 错误数 | > 0 |
