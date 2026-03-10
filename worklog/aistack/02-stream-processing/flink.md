# Flink 详细设计

## 1. 概述

Apache Flink 是平台的实时计算引擎，负责日志解析、指标聚合、实时告警、CDC 处理等流式计算任务。

## 2. 部署架构

### 2.1 Flink on Kubernetes

```
┌─────────────────────────────────────────────────────────────────┐
│                    Flink Kubernetes Deployment                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                   Flink Kubernetes Operator               │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    FlinkDeployment CRD                    │ │
│  │                                                           │ │
│  │  ┌─────────────┐    ┌─────────────────────────────────┐  │ │
│  │  │ JobManager  │    │        TaskManagers              │  │ │
│  │  │  (HA Mode)  │    │  ┌─────┐ ┌─────┐ ┌─────┐       │  │ │
│  │  │             │◄──►│  │ TM1 │ │ TM2 │ │ TM3 │ ...   │  │ │
│  │  │  • REST API │    │  └─────┘ └─────┘ └─────┘       │  │ │
│  │  │  • Web UI   │    │                                 │  │ │
│  │  └─────────────┘    └─────────────────────────────────┘  │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                              │                                  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    State Backend (MinIO)                  │ │
│  │              Checkpoints & Savepoints Storage             │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 安装 Flink Operator

```bash
# 添加 Helm Repo
helm repo add flink-operator-repo https://downloads.apache.org/flink/flink-kubernetes-operator-1.7.0/

# 安装 Operator
helm install flink-kubernetes-operator flink-operator-repo/flink-kubernetes-operator \
  --namespace flink \
  --create-namespace \
  --set webhook.create=true
```

### 2.3 FlinkDeployment 配置

```yaml
apiVersion: flink.apache.org/v1beta1
kind: FlinkDeployment
metadata:
  name: flink-session-cluster
  namespace: flink
spec:
  image: flink:1.18-java17
  flinkVersion: v1_18
  flinkConfiguration:
    # 状态后端
    state.backend: rocksdb
    state.backend.rocksdb.localdir: /opt/flink/rocksdb
    state.checkpoints.dir: s3://minio/flink/checkpoints
    state.savepoints.dir: s3://minio/flink/savepoints

    # 高可用
    high-availability: kubernetes
    high-availability.storageDir: s3://minio/flink/ha

    # 重启策略
    restart-strategy: failure-rate
    restart-strategy.failure-rate.max-failures-per-interval: 3
    restart-strategy.failure-rate.failure-rate-interval: 5min
    restart-strategy.failure-rate.delay: 10s

    # 检查点
    execution.checkpointing.interval: 60000
    execution.checkpointing.mode: EXACTLY_ONCE
    execution.checkpointing.min-pause: 30000
    execution.checkpointing.timeout: 600000

    # TaskManager 资源
    taskmanager.numberOfTaskSlots: "4"
    taskmanager.memory.process.size: 4096m
    taskmanager.memory.managed.fraction: "0.4"

    # S3 配置
    s3.endpoint: http://minio:9000
    s3.path.style.access: "true"
    s3.access-key: ${AWS_ACCESS_KEY_ID}
    s3.secret-key: ${AWS_SECRET_ACCESS_KEY}

  serviceAccount: flink

  jobManager:
    resource:
      memory: "2048m"
      cpu: 1
    replicas: 1

  taskManager:
    resource:
      memory: "4096m"
      cpu: 2
    replicas: 3

  podTemplate:
    spec:
      containers:
        - name: flink-main-container
          env:
            - name: AWS_ACCESS_KEY_ID
              valueFrom:
                secretKeyRef:
                  name: minio-credentials
                  key: access-key
            - name: AWS_SECRET_ACCESS_KEY
              valueFrom:
                secretKeyRef:
                  name: minio-credentials
                  key: secret-key
```

## 3. Flink 作业设计

### 3.1 日志解析作业 (LogParseJob)

```java
// LogParseJob.java
package com.dts.aistack.flink.jobs;

import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.serialization.SimpleStringSchema;
import org.apache.flink.connector.kafka.source.KafkaSource;
import org.apache.flink.connector.kafka.source.enumerator.initializer.OffsetsInitializer;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;

public class LogParseJob {

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();

        // 检查点配置
        env.enableCheckpointing(60000);
        env.getCheckpointConfig().setCheckpointingMode(CheckpointingMode.EXACTLY_ONCE);

        // Kafka Source
        KafkaSource<String> kafkaSource = KafkaSource.<String>builder()
            .setBootstrapServers("kafka:9092")
            .setTopics("logs-mss", "logs-device")
            .setGroupId("flink-log-parser")
            .setStartingOffsets(OffsetsInitializer.committedOffsets(OffsetResetStrategy.EARLIEST))
            .setValueOnlyDeserializer(new SimpleStringSchema())
            .build();

        DataStream<String> rawLogs = env.fromSource(
            kafkaSource,
            WatermarkStrategy.noWatermarks(),
            "Kafka Source"
        );

        // 解析日志
        DataStream<ParsedLog> parsedLogs = rawLogs
            .map(new LogParserFunction())
            .name("Log Parser")
            .filter(log -> log != null)
            .name("Filter Invalid");

        // 分流处理
        // 1. 写入 Elasticsearch (实时检索)
        parsedLogs.addSink(new ElasticsearchSink<>(esConfig))
            .name("ES Sink");

        // 2. 写入 Iceberg (数据湖)
        parsedLogs.sinkTo(icebergSink)
            .name("Iceberg Sink");

        env.execute("Log Parse Job");
    }
}
```

### 3.2 日志解析函数

```java
// LogParserFunction.java
package com.dts.aistack.flink.functions;

import org.apache.flink.api.common.functions.RichMapFunction;
import org.apache.flink.configuration.Configuration;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.regex.Pattern;
import java.util.regex.Matcher;

public class LogParserFunction extends RichMapFunction<String, ParsedLog> {

    private transient ObjectMapper objectMapper;
    private transient Pattern mssPattern;
    private transient Pattern devicePattern;

    @Override
    public void open(Configuration parameters) {
        objectMapper = new ObjectMapper();

        // MSS 日志正则
        mssPattern = Pattern.compile(
            "^(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}\\.\\d{3})\\s+" +
            "\\[(\\w+)\\]\\s+" +
            "\\[(\\w+)\\]\\s+" +
            "(.+)$"
        );

        // 设备日志正则
        devicePattern = Pattern.compile(
            "^(\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{3}Z)\\s+" +
            "\\|(\\w+)\\|" +
            "(\\w+)\\|" +
            "(.+)$"
        );
    }

    @Override
    public ParsedLog map(String rawLog) {
        try {
            // 尝试 JSON 解析
            if (rawLog.startsWith("{")) {
                return objectMapper.readValue(rawLog, ParsedLog.class);
            }

            // MSS 日志解析
            Matcher mssMatcher = mssPattern.matcher(rawLog);
            if (mssMatcher.matches()) {
                return ParsedLog.builder()
                    .timestamp(parseTimestamp(mssMatcher.group(1)))
                    .level(mssMatcher.group(2))
                    .component(mssMatcher.group(3))
                    .message(mssMatcher.group(4))
                    .logType("mss")
                    .build();
            }

            // 设备日志解析
            Matcher deviceMatcher = devicePattern.matcher(rawLog);
            if (deviceMatcher.matches()) {
                return ParsedLog.builder()
                    .timestamp(parseTimestamp(deviceMatcher.group(1)))
                    .level(deviceMatcher.group(2))
                    .deviceId(deviceMatcher.group(3))
                    .message(deviceMatcher.group(4))
                    .logType("device")
                    .build();
            }

            // 无法解析，返回原始日志
            return ParsedLog.builder()
                .timestamp(System.currentTimeMillis())
                .message(rawLog)
                .logType("unknown")
                .build();

        } catch (Exception e) {
            return null;
        }
    }
}
```

### 3.3 指标聚合作业 (MetricAggJob)

```java
// MetricAggJob.java
package com.dts.aistack.flink.jobs;

import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.api.windowing.windows.TimeWindow;

public class MetricAggJob {

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        env.enableCheckpointing(60000);

        // Kafka Source
        KafkaSource<DeviceMetric> kafkaSource = KafkaSource.<DeviceMetric>builder()
            .setBootstrapServers("kafka:9092")
            .setTopics("metrics-device")
            .setGroupId("flink-metric-aggregator")
            .setStartingOffsets(OffsetsInitializer.latest())
            .setValueOnlyDeserializer(new MetricDeserializer())
            .build();

        DataStream<DeviceMetric> metrics = env.fromSource(
            kafkaSource,
            WatermarkStrategy.<DeviceMetric>forBoundedOutOfOrderness(Duration.ofSeconds(5))
                .withTimestampAssigner((event, timestamp) -> event.getTimestamp()),
            "Kafka Source"
        );

        // 1分钟窗口聚合
        DataStream<AggregatedMetric> minuteAgg = metrics
            .keyBy(DeviceMetric::getDeviceId)
            .window(TumblingEventTimeWindows.of(Time.minutes(1)))
            .aggregate(new MetricAggregator())
            .name("1min Aggregation");

        // 5分钟窗口聚合
        DataStream<AggregatedMetric> fiveMinAgg = metrics
            .keyBy(DeviceMetric::getDeviceId)
            .window(TumblingEventTimeWindows.of(Time.minutes(5)))
            .aggregate(new MetricAggregator())
            .name("5min Aggregation");

        // 1小时窗口聚合
        DataStream<AggregatedMetric> hourAgg = metrics
            .keyBy(DeviceMetric::getDeviceId)
            .window(TumblingEventTimeWindows.of(Time.hours(1)))
            .aggregate(new MetricAggregator())
            .name("1hour Aggregation");

        // 写入 Doris
        minuteAgg.addSink(new DorisSink<>("metrics_1min"));
        fiveMinAgg.addSink(new DorisSink<>("metrics_5min"));
        hourAgg.addSink(new DorisSink<>("metrics_1hour"));

        env.execute("Metric Aggregation Job");
    }
}

// MetricAggregator.java
public class MetricAggregator implements AggregateFunction<DeviceMetric, MetricAccumulator, AggregatedMetric> {

    @Override
    public MetricAccumulator createAccumulator() {
        return new MetricAccumulator();
    }

    @Override
    public MetricAccumulator add(DeviceMetric value, MetricAccumulator acc) {
        acc.count++;
        acc.sum += value.getValue();
        acc.min = Math.min(acc.min, value.getValue());
        acc.max = Math.max(acc.max, value.getValue());
        acc.sumSquares += value.getValue() * value.getValue();
        acc.deviceId = value.getDeviceId();
        acc.metricName = value.getMetricName();
        return acc;
    }

    @Override
    public AggregatedMetric getResult(MetricAccumulator acc) {
        double avg = acc.sum / acc.count;
        double variance = (acc.sumSquares / acc.count) - (avg * avg);
        double stddev = Math.sqrt(variance);

        return AggregatedMetric.builder()
            .deviceId(acc.deviceId)
            .metricName(acc.metricName)
            .count(acc.count)
            .min(acc.min)
            .max(acc.max)
            .avg(avg)
            .sum(acc.sum)
            .stddev(stddev)
            .build();
    }

    @Override
    public MetricAccumulator merge(MetricAccumulator a, MetricAccumulator b) {
        a.count += b.count;
        a.sum += b.sum;
        a.min = Math.min(a.min, b.min);
        a.max = Math.max(a.max, b.max);
        a.sumSquares += b.sumSquares;
        return a;
    }
}
```

### 3.4 实时告警作业 (AlertDetectJob)

```java
// AlertDetectJob.java - 使用 Flink CEP
package com.dts.aistack.flink.jobs;

import org.apache.flink.cep.CEP;
import org.apache.flink.cep.PatternStream;
import org.apache.flink.cep.pattern.Pattern;
import org.apache.flink.cep.pattern.conditions.SimpleCondition;

public class AlertDetectJob {

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        env.enableCheckpointing(30000);

        DataStream<DeviceMetric> metrics = // ... Kafka source

        // 告警规则1: 单次阈值超限
        Pattern<DeviceMetric, ?> thresholdPattern = Pattern.<DeviceMetric>begin("alert")
            .where(new SimpleCondition<DeviceMetric>() {
                @Override
                public boolean filter(DeviceMetric metric) {
                    // 温度超过 80 度
                    return "temperature".equals(metric.getMetricName())
                        && metric.getValue() > 80;
                }
            });

        // 告警规则2: 连续异常 (5分钟内连续3次)
        Pattern<DeviceMetric, ?> consecutivePattern = Pattern.<DeviceMetric>begin("first")
            .where(new SimpleCondition<DeviceMetric>() {
                @Override
                public boolean filter(DeviceMetric metric) {
                    return metric.getValue() > 70;
                }
            })
            .next("second")
            .where(new SimpleCondition<DeviceMetric>() {
                @Override
                public boolean filter(DeviceMetric metric) {
                    return metric.getValue() > 70;
                }
            })
            .next("third")
            .where(new SimpleCondition<DeviceMetric>() {
                @Override
                public boolean filter(DeviceMetric metric) {
                    return metric.getValue() > 70;
                }
            })
            .within(Time.minutes(5));

        // 告警规则3: 突增检测 (相邻两个值差异超过 50%)
        Pattern<DeviceMetric, ?> spikePattern = Pattern.<DeviceMetric>begin("baseline")
            .followedBy("spike")
            .where(new IterativeCondition<DeviceMetric>() {
                @Override
                public boolean filter(DeviceMetric spike, Context<DeviceMetric> ctx) {
                    DeviceMetric baseline = ctx.getEventsForPattern("baseline").iterator().next();
                    double change = Math.abs(spike.getValue() - baseline.getValue()) / baseline.getValue();
                    return change > 0.5;
                }
            })
            .within(Time.seconds(30));

        // 应用模式
        PatternStream<DeviceMetric> thresholdPatternStream = CEP.pattern(
            metrics.keyBy(DeviceMetric::getDeviceId),
            thresholdPattern
        );

        // 生成告警
        DataStream<Alert> alerts = thresholdPatternStream.process(
            new PatternProcessFunction<DeviceMetric, Alert>() {
                @Override
                public void processMatch(
                    Map<String, List<DeviceMetric>> match,
                    Context ctx,
                    Collector<Alert> out
                ) {
                    DeviceMetric metric = match.get("alert").get(0);
                    out.collect(Alert.builder()
                        .alertId(UUID.randomUUID().toString())
                        .deviceId(metric.getDeviceId())
                        .alertType("THRESHOLD_EXCEEDED")
                        .severity("HIGH")
                        .message(String.format("Temperature %.2f exceeds threshold 80",
                            metric.getValue()))
                        .timestamp(System.currentTimeMillis())
                        .build());
                }
            }
        );

        // 发送告警
        alerts.addSink(new AlertServiceSink());

        env.execute("Alert Detection Job");
    }
}
```

## 4. Flink SQL 作业

### 4.1 SQL 作业配置

```yaml
# flink-sql-job.yaml
apiVersion: flink.apache.org/v1beta1
kind: FlinkSessionJob
metadata:
  name: log-analysis-sql
  namespace: flink
spec:
  deploymentName: flink-session-cluster
  job:
    jarURI: local:///opt/flink/lib/flink-sql-runner.jar
    args:
      - "-f"
      - "/opt/flink/sql/log-analysis.sql"
```

### 4.2 SQL 脚本示例

```sql
-- log-analysis.sql

-- 创建 Kafka Source 表
CREATE TABLE logs_source (
    log_id STRING,
    device_id STRING,
    log_level STRING,
    message STRING,
    `timestamp` TIMESTAMP(3),
    WATERMARK FOR `timestamp` AS `timestamp` - INTERVAL '5' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'logs-device',
    'properties.bootstrap.servers' = 'kafka:9092',
    'properties.group.id' = 'flink-sql-log-analysis',
    'scan.startup.mode' = 'latest-offset',
    'format' = 'json'
);

-- 创建 Doris Sink 表
CREATE TABLE log_stats_sink (
    window_start TIMESTAMP(3),
    window_end TIMESTAMP(3),
    device_id STRING,
    log_level STRING,
    log_count BIGINT,
    PRIMARY KEY (window_start, device_id, log_level) NOT ENFORCED
) WITH (
    'connector' = 'doris',
    'fenodes' = 'doris-fe:8030',
    'table.identifier' = 'dws.log_stats_1min',
    'username' = 'root',
    'password' = '',
    'sink.properties.format' = 'json',
    'sink.buffer-count' = '3',
    'sink.buffer-size' = '1mb'
);

-- 1分钟窗口统计
INSERT INTO log_stats_sink
SELECT
    TUMBLE_START(`timestamp`, INTERVAL '1' MINUTE) AS window_start,
    TUMBLE_END(`timestamp`, INTERVAL '1' MINUTE) AS window_end,
    device_id,
    log_level,
    COUNT(*) AS log_count
FROM logs_source
GROUP BY
    TUMBLE(`timestamp`, INTERVAL '1' MINUTE),
    device_id,
    log_level;

-- 错误日志告警
CREATE TABLE alert_sink (
    alert_id STRING,
    device_id STRING,
    alert_type STRING,
    message STRING,
    `timestamp` TIMESTAMP(3)
) WITH (
    'connector' = 'kafka',
    'topic' = 'alerts',
    'properties.bootstrap.servers' = 'kafka:9092',
    'format' = 'json'
);

INSERT INTO alert_sink
SELECT
    UUID() AS alert_id,
    device_id,
    'ERROR_SPIKE' AS alert_type,
    CONCAT('High error rate detected: ', CAST(error_count AS STRING), ' errors in 1 minute') AS message,
    window_end AS `timestamp`
FROM (
    SELECT
        device_id,
        TUMBLE_END(`timestamp`, INTERVAL '1' MINUTE) AS window_end,
        COUNT(*) FILTER (WHERE log_level = 'ERROR') AS error_count
    FROM logs_source
    GROUP BY
        TUMBLE(`timestamp`, INTERVAL '1' MINUTE),
        device_id
)
WHERE error_count > 10;
```

## 5. Connector 配置

### 5.1 Kafka Connector

```xml
<!-- pom.xml 依赖 -->
<dependency>
    <groupId>org.apache.flink</groupId>
    <artifactId>flink-connector-kafka</artifactId>
    <version>${flink.version}</version>
</dependency>
```

### 5.2 Iceberg Connector

```java
// Iceberg Sink 配置
TableLoader tableLoader = TableLoader.fromCatalog(
    CatalogUtil.buildIcebergCatalog("nessie", catalogProperties, new Configuration()),
    TableIdentifier.of("ods", "device_logs")
);

FlinkSink.forRowData(parsedLogs)
    .tableLoader(tableLoader)
    .upsert(true)
    .equalityFieldColumns(Arrays.asList("log_id"))
    .build();
```

### 5.3 Doris Connector

```java
// Doris Sink 配置
DorisSink.Builder<AggregatedMetric> builder = DorisSink.builder();
builder.setDorisOptions(DorisOptions.builder()
        .setFenodes("doris-fe:8030")
        .setTableIdentifier("dws.metrics_1min")
        .setUsername("root")
        .setPassword("")
        .build())
    .setDorisExecutionOptions(DorisExecutionOptions.builder()
        .setLabelPrefix("flink-metrics")
        .setBufferCount(3)
        .setBufferSize(1024 * 1024)
        .setCheckInterval(10000)
        .setMaxRetries(3)
        .build())
    .setSerializer(new JsonDebeziumSchemaSerializer());
```

## 6. 状态管理

### 6.1 RocksDB 状态后端

```yaml
# flink-conf.yaml
state.backend: rocksdb
state.backend.rocksdb.localdir: /opt/flink/rocksdb
state.backend.rocksdb.memory.managed: true
state.backend.rocksdb.memory.fixed-per-slot: 256mb

# 增量检查点
state.backend.incremental: true
state.backend.rocksdb.checkpoint.transfer.thread.num: 4
```

### 6.2 检查点配置

```yaml
# 检查点配置
execution.checkpointing.interval: 60000
execution.checkpointing.mode: EXACTLY_ONCE
execution.checkpointing.min-pause: 30000
execution.checkpointing.timeout: 600000
execution.checkpointing.max-concurrent-checkpoints: 1
execution.checkpointing.externalized-checkpoint-retention: RETAIN_ON_CANCELLATION

# 存储配置
state.checkpoints.dir: s3://minio/flink/checkpoints
state.savepoints.dir: s3://minio/flink/savepoints
```

## 7. 监控与运维

### 7.1 Prometheus 指标

```yaml
# 启用指标
metrics.reporters: prometheus
metrics.reporter.prometheus.class: org.apache.flink.metrics.prometheus.PrometheusReporter
metrics.reporter.prometheus.port: 9250
```

### 7.2 关键监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| flink_jobmanager_job_uptime | 作业运行时间 | - |
| flink_taskmanager_job_task_numRecordsIn | 输入记录数 | 持续为 0 |
| flink_taskmanager_job_task_numRecordsOut | 输出记录数 | 持续为 0 |
| flink_jobmanager_job_lastCheckpointDuration | 检查点耗时 | > 5min |
| flink_taskmanager_Status_JVM_Memory_Heap_Used | 堆内存使用 | > 80% |

### 7.3 作业管理

```bash
# 提交作业
flink run -m kubernetes-session \
  -Dkubernetes.cluster-id=flink-session-cluster \
  -Dkubernetes.namespace=flink \
  /opt/flink/jobs/log-parse-job.jar

# 停止作业 (带 savepoint)
flink cancel -m kubernetes-session \
  -Dkubernetes.cluster-id=flink-session-cluster \
  -s s3://minio/flink/savepoints \
  <job-id>

# 从 savepoint 恢复
flink run -m kubernetes-session \
  -Dkubernetes.cluster-id=flink-session-cluster \
  -s s3://minio/flink/savepoints/<savepoint-id> \
  /opt/flink/jobs/log-parse-job.jar
```

## 8. 最佳实践

### 8.1 性能优化

1. **并行度设置**：根据 Kafka 分区数设置合理并行度
2. **状态清理**：配置 TTL 清理过期状态
3. **背压处理**：监控背压指标，调整资源或优化逻辑
4. **序列化**：使用高效序列化（Avro、Protobuf）

### 8.2 容错设计

1. **检查点对齐**：选择合适的检查点间隔
2. **重启策略**：配置合理的重启次数和延迟
3. **幂等写入**：Sink 端实现幂等或事务写入
4. **死信队列**：处理失败数据写入死信队列

### 8.3 资源规划

| 作业类型 | TaskManager 内存 | 并行度 | Slot |
|----------|------------------|--------|------|
| 日志解析 | 4GB | 12 | 4 |
| 指标聚合 | 4GB | 24 | 4 |
| 告警检测 | 2GB | 6 | 2 |
| CDC 处理 | 2GB | 6 | 2 |
