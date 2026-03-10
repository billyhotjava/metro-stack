# Apache Doris 详细设计

## 1. 概述

Apache Doris 是高性能的实时分析数据库，用于存储 DWS/ADS 层数据，提供亚秒级查询响应和高并发支持。

## 2. 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                      Doris Architecture                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                      Clients                              │ │
│  │    BI Tools  │  dbt  │  Trino  │  Applications            │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                  Frontend (FE) Cluster                    │ │
│  │                                                           │ │
│  │  ┌─────────┐    ┌─────────┐    ┌─────────┐              │ │
│  │  │ Leader  │    │Follower │    │Follower │              │ │
│  │  │   FE    │◄──►│   FE    │◄──►│   FE    │              │ │
│  │  └─────────┘    └─────────┘    └─────────┘              │ │
│  │                                                           │ │
│  │  • Query Planning    • Metadata Management               │ │
│  │  • Load Balancing    • User Authentication               │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                  Backend (BE) Cluster                     │ │
│  │                                                           │ │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │ │
│  │  │   BE1   │  │   BE2   │  │   BE3   │  │   BE4   │    │ │
│  │  │         │  │         │  │         │  │         │    │ │
│  │  │ Tablet  │  │ Tablet  │  │ Tablet  │  │ Tablet  │    │ │
│  │  │ Replica │  │ Replica │  │ Replica │  │ Replica │    │ │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │ │
│  │                                                           │ │
│  │  • Query Execution    • Data Storage                     │ │
│  │  • Data Compaction    • Vectorized Engine                │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3. Kubernetes 部署

### 3.1 使用 Doris Operator

```yaml
# 安装 Doris Operator
apiVersion: v1
kind: Namespace
metadata:
  name: doris
---
apiVersion: doris.apache.org/v1
kind: DorisCluster
metadata:
  name: doris-cluster
  namespace: doris
spec:
  feSpec:
    replicas: 3
    image: apache/doris:2.0.3-fe
    service:
      type: ClusterIP
    resource:
      requests:
        cpu: "2"
        memory: "8Gi"
      limits:
        cpu: "4"
        memory: "16Gi"
    configMap:
      fe.conf: |
        LOG_DIR = ${DORIS_HOME}/log
        DATE = $(date +%Y%m%d-%H%M%S)
        JAVA_OPTS="-Xmx8192m -XX:+UseG1GC"
        meta_delay_toleration_second = 300
        enable_fqdn_mode = true
    persistentVolume:
      enabled: true
      storageClass: fast-ssd
      storage: 100Gi

  beSpec:
    replicas: 3
    image: apache/doris:2.0.3-be
    resource:
      requests:
        cpu: "4"
        memory: "16Gi"
      limits:
        cpu: "8"
        memory: "32Gi"
    configMap:
      be.conf: |
        LOG_DIR = ${DORIS_HOME}/log
        JAVA_OPTS="-Xmx4096m"
        mem_limit = 80%
        storage_root_path = /opt/doris/storage
        enable_vectorized_engine = true
    persistentVolumes:
    - name: storage
      enabled: true
      storageClass: fast-ssd
      storage: 500Gi
      mountPath: /opt/doris/storage
```

### 3.2 Service 配置

```yaml
apiVersion: v1
kind: Service
metadata:
  name: doris-fe
  namespace: doris
spec:
  type: ClusterIP
  selector:
    app: doris-fe
  ports:
  - name: http
    port: 8030
    targetPort: 8030
  - name: rpc
    port: 9020
    targetPort: 9020
  - name: query
    port: 9030
    targetPort: 9030
  - name: edit-log
    port: 9010
    targetPort: 9010
```

## 4. 数据模型

### 4.1 DWS 层表 (Aggregate 模型)

```sql
-- DWS 设备指标聚合表 (1小时)
CREATE TABLE dws.device_metrics_1h (
    event_hour DATETIME NOT NULL COMMENT '统计小时',
    device_id VARCHAR(64) NOT NULL COMMENT '设备ID',
    metric_name VARCHAR(64) NOT NULL COMMENT '指标名称',
    line_id VARCHAR(32) COMMENT '线路ID',
    station_id VARCHAR(32) COMMENT '站点ID',

    cnt BIGINT SUM DEFAULT "0" COMMENT '样本数',
    sum_value DOUBLE SUM DEFAULT "0" COMMENT '求和',
    min_value DOUBLE MIN DEFAULT "999999" COMMENT '最小值',
    max_value DOUBLE MAX DEFAULT "0" COMMENT '最大值',
    avg_value DOUBLE REPLACE DEFAULT "0" COMMENT '平均值'
)
AGGREGATE KEY(event_hour, device_id, metric_name, line_id, station_id)
PARTITION BY RANGE(event_hour) (
    FROM ("2025-01-01") TO ("2026-01-01") INTERVAL 1 MONTH
)
DISTRIBUTED BY HASH(device_id) BUCKETS 16
PROPERTIES (
    "replication_num" = "3",
    "storage_medium" = "SSD",
    "storage_cooldown_time" = "604800"
);

-- DWS 告警统计表 (按天)
CREATE TABLE dws.alert_stats_daily (
    event_date DATE NOT NULL COMMENT '统计日期',
    line_id VARCHAR(32) NOT NULL COMMENT '线路ID',
    station_id VARCHAR(32) NOT NULL COMMENT '站点ID',
    device_type VARCHAR(32) NOT NULL COMMENT '设备类型',
    alert_level VARCHAR(16) NOT NULL COMMENT '告警级别',

    alert_count BIGINT SUM DEFAULT "0" COMMENT '告警次数',
    device_count BIGINT REPLACE DEFAULT "0" COMMENT '涉及设备数'
)
AGGREGATE KEY(event_date, line_id, station_id, device_type, alert_level)
PARTITION BY RANGE(event_date) (
    FROM ("2025-01-01") TO ("2026-01-01") INTERVAL 1 MONTH
)
DISTRIBUTED BY HASH(line_id) BUCKETS 8
PROPERTIES (
    "replication_num" = "3"
);

-- DWS 日志统计表
CREATE TABLE dws.log_stats_1min (
    window_start DATETIME NOT NULL COMMENT '窗口开始',
    window_end DATETIME NOT NULL COMMENT '窗口结束',
    device_id VARCHAR(64) NOT NULL COMMENT '设备ID',
    log_level VARCHAR(16) NOT NULL COMMENT '日志级别',

    log_count BIGINT SUM DEFAULT "0" COMMENT '日志数量'
)
AGGREGATE KEY(window_start, window_end, device_id, log_level)
PARTITION BY RANGE(window_start) (
    FROM ("2025-01-01") TO ("2026-01-01") INTERVAL 1 DAY
)
DISTRIBUTED BY HASH(device_id) BUCKETS 16
PROPERTIES (
    "replication_num" = "3",
    "dynamic_partition.enable" = "true",
    "dynamic_partition.time_unit" = "DAY",
    "dynamic_partition.start" = "-7",
    "dynamic_partition.end" = "3",
    "dynamic_partition.prefix" = "p"
);
```

### 4.2 ADS 层表 (Unique/Duplicate 模型)

```sql
-- ADS 设备健康评分表
CREATE TABLE ads.device_health_score (
    device_id VARCHAR(64) NOT NULL COMMENT '设备ID',
    update_time DATETIME NOT NULL COMMENT '更新时间',
    device_name VARCHAR(128) COMMENT '设备名称',
    device_type VARCHAR(32) COMMENT '设备类型',
    line_id VARCHAR(32) COMMENT '线路ID',
    station_id VARCHAR(32) COMMENT '站点ID',

    health_score DECIMAL(5,2) COMMENT '健康评分 0-100',
    risk_level VARCHAR(16) COMMENT '风险等级',
    anomaly_count INT COMMENT '近24小时异常次数',
    last_maintenance_date DATE COMMENT '上次维护日期',
    predicted_failure_date DATE COMMENT '预测故障日期',
    recommendation TEXT COMMENT '维护建议'
)
UNIQUE KEY(device_id)
DISTRIBUTED BY HASH(device_id) BUCKETS 16
PROPERTIES (
    "replication_num" = "3",
    "enable_unique_key_merge_on_write" = "true"
);

-- ADS 实时看板数据
CREATE TABLE ads.realtime_dashboard (
    dashboard_id VARCHAR(32) NOT NULL COMMENT '看板ID',
    metric_key VARCHAR(64) NOT NULL COMMENT '指标KEY',
    update_time DATETIME NOT NULL COMMENT '更新时间',

    metric_value DOUBLE COMMENT '指标值',
    metric_unit VARCHAR(16) COMMENT '单位',
    trend VARCHAR(16) COMMENT '趋势 UP/DOWN/STABLE',
    compare_value DOUBLE COMMENT '环比值'
)
UNIQUE KEY(dashboard_id, metric_key)
DISTRIBUTED BY HASH(dashboard_id) BUCKETS 4
PROPERTIES (
    "replication_num" = "3",
    "enable_unique_key_merge_on_write" = "true"
);

-- ADS 故障诊断报告
CREATE TABLE ads.diagnosis_reports (
    report_id VARCHAR(64) NOT NULL COMMENT '报告ID',
    create_time DATETIME NOT NULL COMMENT '创建时间',
    device_id VARCHAR(64) COMMENT '设备ID',
    fault_type VARCHAR(64) COMMENT '故障类型',

    symptom TEXT COMMENT '故障现象',
    root_cause TEXT COMMENT '根因分析',
    solution TEXT COMMENT '解决方案',
    confidence DECIMAL(5,2) COMMENT 'AI置信度',
    status VARCHAR(16) COMMENT '状态',
    feedback VARCHAR(16) COMMENT '反馈'
)
UNIQUE KEY(report_id)
PARTITION BY RANGE(create_time) (
    FROM ("2025-01-01") TO ("2026-01-01") INTERVAL 1 MONTH
)
DISTRIBUTED BY HASH(report_id) BUCKETS 8
PROPERTIES (
    "replication_num" = "3"
);
```

## 5. 数据导入

### 5.1 Flink Doris Connector

```java
// Flink 写入 Doris
DorisSink<AggregatedMetric> dorisSink = DorisSink.<AggregatedMetric>builder()
    .setDorisOptions(DorisOptions.builder()
        .setFenodes("doris-fe:8030")
        .setTableIdentifier("dws.device_metrics_1h")
        .setUsername("root")
        .setPassword("")
        .build())
    .setDorisExecutionOptions(DorisExecutionOptions.builder()
        .setLabelPrefix("flink-dws")
        .setStreamLoadProp(Properties.builder()
            .put("format", "json")
            .put("read_json_by_line", "true")
            .build())
        .setDeletable(false)
        .setBufferCount(3)
        .setBufferSize(1024 * 1024)
        .setCheckInterval(10000)
        .setMaxRetries(3)
        .build())
    .setSerializer(JsonDebeziumSchemaSerializer.builder()
        .setDorisOptions(dorisOptions)
        .build())
    .build();
```

### 5.2 Stream Load

```bash
# Stream Load 导入
curl -X PUT \
  -H "Authorization: Basic $(echo -n 'root:' | base64)" \
  -H "Expect:100-continue" \
  -H "format: json" \
  -H "strip_outer_array: true" \
  -T data.json \
  "http://doris-fe:8030/api/dws/device_metrics_1h/_stream_load"
```

### 5.3 Routine Load (Kafka)

```sql
-- 从 Kafka 持续导入
CREATE ROUTINE LOAD dws.kafka_metrics_load ON device_metrics_1h
COLUMNS(
    event_hour,
    device_id,
    metric_name,
    line_id,
    station_id,
    cnt,
    sum_value,
    min_value,
    max_value,
    avg_value
)
PROPERTIES (
    "desired_concurrent_number" = "3",
    "max_batch_interval" = "10",
    "max_batch_rows" = "100000",
    "max_batch_size" = "104857600",
    "strict_mode" = "false",
    "format" = "json",
    "jsonpaths" = "[\"$.event_hour\",\"$.device_id\",\"$.metric_name\",\"$.line_id\",\"$.station_id\",\"$.cnt\",\"$.sum_value\",\"$.min_value\",\"$.max_value\",\"$.avg_value\"]"
)
FROM KAFKA (
    "kafka_broker_list" = "kafka:9092",
    "kafka_topic" = "dws_metrics",
    "property.group.id" = "doris_consumer",
    "property.kafka_default_offsets" = "OFFSET_END"
);

-- 查看 Routine Load 状态
SHOW ROUTINE LOAD FOR dws.kafka_metrics_load;
```

## 6. Trino 集成

### 6.1 Trino Catalog 配置

```properties
# /etc/trino/catalog/doris.properties
connector.name=jdbc
connection-url=jdbc:mysql://doris-fe:9030
connection-user=root
connection-password=
```

### 6.2 联邦查询示例

```sql
-- Iceberg + Doris 联邦查询
SELECT
    d.device_id,
    d.device_name,
    m.avg_value as avg_temperature,
    l.error_count
FROM doris.ads.device_health_score d
JOIN doris.dws.device_metrics_1h m
    ON d.device_id = m.device_id
    AND m.metric_name = 'temperature'
    AND m.event_hour >= DATE_TRUNC('day', CURRENT_TIMESTAMP)
LEFT JOIN (
    SELECT device_id, COUNT(*) as error_count
    FROM iceberg.dwd.device_logs
    WHERE log_level = 'ERROR'
        AND event_date = CURRENT_DATE
    GROUP BY device_id
) l ON d.device_id = l.device_id
WHERE d.health_score < 80;
```

## 7. 物化视图

```sql
-- 创建物化视图
CREATE MATERIALIZED VIEW mv_device_daily_summary AS
SELECT
    DATE_TRUNC('day', event_hour) as event_date,
    device_id,
    line_id,
    SUM(cnt) as total_samples,
    AVG(avg_value) as daily_avg,
    MIN(min_value) as daily_min,
    MAX(max_value) as daily_max
FROM dws.device_metrics_1h
GROUP BY DATE_TRUNC('day', event_hour), device_id, line_id;

-- 刷新物化视图
REFRESH MATERIALIZED VIEW mv_device_daily_summary;
```

## 8. 运维管理

### 8.1 常用命令

```sql
-- 查看集群状态
SHOW BACKENDS;
SHOW FRONTENDS;

-- 查看表状态
SHOW TABLE STATUS FROM dws;

-- 查看 Compaction 状态
SHOW TABLET FROM dws.device_metrics_1h;

-- 手动 Compaction
ALTER TABLE dws.device_metrics_1h COMPACT;

-- 查看导入任务
SHOW LOAD FROM dws;

-- 查看 Routine Load
SHOW ROUTINE LOAD;
```

### 8.2 监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| be_tablet_compaction_score | Compaction 评分 | > 100 |
| be_disk_used_pct | 磁盘使用率 | > 80% |
| fe_query_latency_ms | 查询延迟 | > 1000ms |
| be_load_rows_per_second | 导入速率 | < 10000 |

## 9. 性能优化

### 9.1 查询优化

```sql
-- 使用 Colocate Join
CREATE TABLE dws.device_metrics_1h (...)
DISTRIBUTED BY HASH(device_id) BUCKETS 16
PROPERTIES (
    "colocate_with" = "device_group"
);

-- 使用 Bitmap 索引
CREATE INDEX idx_device_type ON ads.device_health_score(device_type)
USING BITMAP;

-- 使用 Bloom Filter
ALTER TABLE dws.device_metrics_1h
SET ("bloom_filter_columns" = "device_id,metric_name");
```

### 9.2 导入优化

- **批量导入**：单次导入至少 100MB
- **并发控制**：避免同时大量小批量导入
- **Compaction**：监控 Compaction 积压
- **分区裁剪**：合理设计分区策略
