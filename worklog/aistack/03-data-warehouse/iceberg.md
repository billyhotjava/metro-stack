# Apache Iceberg 详细设计

## 1. 概述

Apache Iceberg 是开放的表格式标准，用于存储 ODS/DWD 层数据，提供 ACID 事务、时间旅行、Schema 演进等能力。

## 2. 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                     Iceberg Architecture                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    Query Engines                          │ │
│  │    Trino    │    Flink    │    Spark    │    dbt          │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    Nessie Catalog                         │ │
│  │              (Git-like Version Control)                   │ │
│  │                                                           │ │
│  │  • Branch Management                                      │ │
│  │  • Transaction Isolation                                  │ │
│  │  • Audit History                                          │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                   Iceberg Tables                          │ │
│  │                                                           │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │ │
│  │  │  Metadata   │  │  Manifest   │  │    Data     │      │ │
│  │  │   Files     │  │   Lists     │  │   Files     │      │ │
│  │  │  (.json)    │  │  (.avro)    │  │  (.parquet) │      │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                       MinIO                               │ │
│  │                 (Object Storage)                          │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3. Kubernetes 部署

### 3.1 Nessie Catalog 部署

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nessie
  namespace: dts-aistack
spec:
  replicas: 1
  selector:
    matchLabels:
      app: nessie
  template:
    metadata:
      labels:
        app: nessie
    spec:
      containers:
      - name: nessie
        image: projectnessie/nessie:0.76.0
        ports:
        - containerPort: 19120
        env:
        - name: NESSIE_VERSION_STORE_TYPE
          value: "JDBC"
        - name: QUARKUS_DATASOURCE_JDBC_URL
          value: "jdbc:postgresql://postgresql:5432/nessie"
        - name: QUARKUS_DATASOURCE_USERNAME
          valueFrom:
            secretKeyRef:
              name: nessie-db-secret
              key: username
        - name: QUARKUS_DATASOURCE_PASSWORD
          valueFrom:
            secretKeyRef:
              name: nessie-db-secret
              key: password
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: nessie
  namespace: dts-aistack
spec:
  selector:
    app: nessie
  ports:
  - port: 19120
    targetPort: 19120
```

### 3.2 MinIO 配置

```yaml
# 确保 MinIO Bucket 存在
apiVersion: batch/v1
kind: Job
metadata:
  name: minio-init-iceberg
  namespace: dts-aistack
spec:
  template:
    spec:
      containers:
      - name: mc
        image: minio/mc:latest
        command:
        - /bin/sh
        - -c
        - |
          mc alias set myminio http://minio:9000 $MINIO_ACCESS_KEY $MINIO_SECRET_KEY
          mc mb --ignore-existing myminio/lakehouse
          mc mb --ignore-existing myminio/lakehouse/warehouse
        env:
        - name: MINIO_ACCESS_KEY
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: access-key
        - name: MINIO_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: minio-credentials
              key: secret-key
      restartPolicy: OnFailure
```

## 4. 表设计

### 4.1 ODS 层表

```sql
-- ODS 设备日志表
CREATE TABLE ods.device_logs (
    log_id STRING,
    device_id STRING,
    log_level STRING,
    message STRING,
    raw_data STRING,
    source_system STRING,
    ingest_time TIMESTAMP,
    event_time TIMESTAMP
)
USING iceberg
PARTITIONED BY (days(event_time), source_system)
TBLPROPERTIES (
    'format-version' = '2',
    'write.format.default' = 'parquet',
    'write.parquet.compression-codec' = 'zstd',
    'write.metadata.delete-after-commit.enabled' = 'true',
    'write.metadata.previous-versions-max' = '100',
    'history.expire.max-snapshot-age-ms' = '604800000'
);

-- ODS 设备指标表
CREATE TABLE ods.device_metrics (
    metric_id STRING,
    device_id STRING,
    metric_name STRING,
    metric_value DOUBLE,
    unit STRING,
    tags MAP<STRING, STRING>,
    event_time TIMESTAMP,
    ingest_time TIMESTAMP
)
USING iceberg
PARTITIONED BY (days(event_time), device_id)
TBLPROPERTIES (
    'format-version' = '2',
    'write.format.default' = 'parquet',
    'write.target-file-size-bytes' = '134217728'
);

-- ODS 工单表
CREATE TABLE ods.work_orders (
    order_id STRING,
    order_no STRING,
    device_id STRING,
    order_type STRING,
    status STRING,
    description STRING,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    cdc_op STRING,
    cdc_time TIMESTAMP
)
USING iceberg
PARTITIONED BY (months(created_at))
TBLPROPERTIES (
    'format-version' = '2',
    'write.upsert.enabled' = 'true'
);
```

### 4.2 DWD 层表

```sql
-- DWD 设备日志明细表
CREATE TABLE dwd.device_logs (
    log_id STRING,
    device_id STRING,
    device_name STRING,
    device_type STRING,
    station_id STRING,
    station_name STRING,
    line_id STRING,
    log_level STRING,
    log_category STRING,
    message STRING,
    parsed_fields MAP<STRING, STRING>,
    event_time TIMESTAMP,
    event_date DATE,
    event_hour INT
)
USING iceberg
PARTITIONED BY (event_date, line_id)
TBLPROPERTIES (
    'format-version' = '2',
    'write.format.default' = 'parquet',
    'write.parquet.compression-codec' = 'zstd'
);

-- DWD 设备指标明细表
CREATE TABLE dwd.device_metrics (
    metric_id STRING,
    device_id STRING,
    device_name STRING,
    device_type STRING,
    station_id STRING,
    line_id STRING,
    metric_name STRING,
    metric_value DOUBLE,
    unit STRING,
    is_anomaly BOOLEAN,
    anomaly_score DOUBLE,
    event_time TIMESTAMP,
    event_date DATE
)
USING iceberg
PARTITIONED BY (event_date, metric_name)
TBLPROPERTIES (
    'format-version' = '2'
);
```

## 5. Trino 集成

### 5.1 Trino Catalog 配置

```properties
# /etc/trino/catalog/iceberg.properties
connector.name=iceberg
iceberg.catalog.type=nessie
iceberg.nessie.uri=http://nessie:19120/api/v1
iceberg.nessie.default-branch=main
iceberg.nessie.default-warehouse-dir=s3://lakehouse/warehouse

# S3 配置
hive.s3.endpoint=http://minio:9000
hive.s3.path-style-access=true
hive.s3.aws-access-key=${ENV:AWS_ACCESS_KEY_ID}
hive.s3.aws-secret-key=${ENV:AWS_SECRET_ACCESS_KEY}

# 性能优化
iceberg.max-partitions-per-writer=100
iceberg.target-max-file-size=128MB
```

### 5.2 Trino 查询示例

```sql
-- 时间旅行查询
SELECT * FROM iceberg.ods.device_logs
FOR VERSION AS OF 123456789;

-- 查看表历史
SELECT * FROM iceberg.ods."device_logs$snapshots";

-- 查看分区
SELECT * FROM iceberg.ods."device_logs$partitions";

-- Schema 演进
ALTER TABLE iceberg.ods.device_logs
ADD COLUMN severity STRING;

-- 分区演进
ALTER TABLE iceberg.ods.device_logs
ADD PARTITION FIELD bucket(device_id, 16);
```

## 6. Flink 集成

### 6.1 Flink Iceberg Sink

```java
// Flink Iceberg Sink 配置
import org.apache.iceberg.flink.sink.FlinkSink;
import org.apache.iceberg.flink.TableLoader;

public class IcebergSinkJob {

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();

        // 配置 Iceberg Catalog
        Map<String, String> catalogProperties = new HashMap<>();
        catalogProperties.put("type", "nessie");
        catalogProperties.put("uri", "http://nessie:19120/api/v1");
        catalogProperties.put("ref", "main");
        catalogProperties.put("warehouse", "s3://lakehouse/warehouse");
        catalogProperties.put("s3.endpoint", "http://minio:9000");

        // 创建 TableLoader
        TableLoader tableLoader = TableLoader.fromCatalog(
            CatalogUtil.buildIcebergCatalog("nessie", catalogProperties, new Configuration()),
            TableIdentifier.of("ods", "device_logs")
        );

        // Kafka Source
        DataStream<DeviceLog> logs = // ... Kafka source

        // 写入 Iceberg
        FlinkSink.forRowData(logs)
            .tableLoader(tableLoader)
            .overwrite(false)
            .upsert(true)
            .equalityFieldColumns(Arrays.asList("log_id"))
            .distributionMode(DistributionMode.HASH)
            .build();

        env.execute("Iceberg Sink Job");
    }
}
```

### 6.2 Flink SQL 写入 Iceberg

```sql
-- 创建 Iceberg Catalog
CREATE CATALOG iceberg_catalog WITH (
    'type' = 'iceberg',
    'catalog-type' = 'nessie',
    'uri' = 'http://nessie:19120/api/v1',
    'ref' = 'main',
    'warehouse' = 's3://lakehouse/warehouse',
    's3.endpoint' = 'http://minio:9000',
    's3.path-style-access' = 'true'
);

-- 使用 Catalog
USE CATALOG iceberg_catalog;

-- 写入数据
INSERT INTO ods.device_logs
SELECT
    log_id,
    device_id,
    log_level,
    message,
    raw_data,
    source_system,
    CURRENT_TIMESTAMP as ingest_time,
    event_time
FROM kafka_logs;
```

## 7. 维护操作

### 7.1 压缩小文件

```sql
-- Trino 执行压缩
ALTER TABLE iceberg.ods.device_logs EXECUTE optimize
WHERE event_date >= DATE '2025-01-01';

-- 或使用 Spark
CALL iceberg.system.rewrite_data_files(
    table => 'ods.device_logs',
    strategy => 'binpack',
    options => map('target-file-size-bytes', '134217728')
);
```

### 7.2 过期快照清理

```sql
-- 清理过期快照
CALL iceberg.system.expire_snapshots(
    table => 'ods.device_logs',
    older_than => TIMESTAMP '2025-01-01 00:00:00',
    retain_last => 10
);

-- 删除孤立文件
CALL iceberg.system.remove_orphan_files(
    table => 'ods.device_logs',
    older_than => TIMESTAMP '2025-01-01 00:00:00'
);
```

### 7.3 分支管理 (Nessie)

```bash
# 创建分支
curl -X POST "http://nessie:19120/api/v1/trees/branch/dev" \
  -H "Content-Type: application/json" \
  -d '{"hash": null}'

# 查看分支
curl "http://nessie:19120/api/v1/trees"

# 合并分支
curl -X POST "http://nessie:19120/api/v1/trees/branch/main/merge" \
  -H "Content-Type: application/json" \
  -d '{"fromRefName": "dev"}'
```

## 8. 监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| 表文件数 | 数据文件数量 | > 10000 需压缩 |
| 快照数 | 历史快照数量 | > 100 需清理 |
| 文件大小 | 平均文件大小 | < 10MB 需压缩 |
| 写入延迟 | 数据写入延迟 | > 5min |

## 9. 最佳实践

### 9.1 分区策略

```sql
-- 时间 + 业务字段分区
PARTITIONED BY (days(event_time), line_id)

-- 大表加 bucket 分区
PARTITIONED BY (days(event_time), bucket(16, device_id))
```

### 9.2 写入优化

- **批量写入**：避免小文件，单次写入至少 100MB
- **压缩编码**：使用 zstd 压缩
- **目标文件大小**：128MB - 512MB
- **分区裁剪**：查询时指定分区条件

### 9.3 Schema 演进

```sql
-- 安全的 Schema 变更
ALTER TABLE ADD COLUMN new_column STRING;  -- 安全
ALTER TABLE RENAME COLUMN old TO new;       -- 安全
ALTER TABLE DROP COLUMN unused;             -- 需谨慎
```
