# Kafka 详细设计

## 1. 概述

Apache Kafka 作为平台的消息缓冲层，承担实时数据流的统一入口，为下游的 Flink、SeaTunnel 等组件提供可靠的数据管道。

## 2. 部署架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Kafka Cluster Architecture                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                        ┌─────────────────────────┐                          │
│                        │      Producers          │                          │
│                        │ Telegraf│Filebeat│ST    │                          │
│                        └───────────┬─────────────┘                          │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         Kafka Cluster                                │   │
│  │                                                                      │   │
│  │  ┌──────────┐    ┌──────────┐    ┌──────────┐                      │   │
│  │  │ Broker 0 │    │ Broker 1 │    │ Broker 2 │                      │   │
│  │  │ (Kraft)  │    │ (Kraft)  │    │ (Kraft)  │                      │   │
│  │  └──────────┘    └──────────┘    └──────────┘                      │   │
│  │       │               │               │                             │   │
│  │       └───────────────┴───────────────┘                             │   │
│  │                       │                                              │   │
│  │              ┌────────┴────────┐                                    │   │
│  │              │  Topic Partitions │                                   │   │
│  │              │  (Replicated)    │                                    │   │
│  │              └─────────────────┘                                    │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│                        ┌─────────────────────────┐                          │
│                        │      Consumers          │                          │
│                        │ Flink│SeaTunnel│ES      │                          │
│                        └─────────────────────────┘                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 3. Kubernetes 部署

### 3.1 使用 Strimzi Operator

```yaml
# 安装 Strimzi Operator
apiVersion: v1
kind: Namespace
metadata:
  name: kafka
---
# Kafka 集群定义
apiVersion: kafka.strimzi.io/v1beta2
kind: Kafka
metadata:
  name: dts-kafka
  namespace: kafka
spec:
  kafka:
    version: 3.6.1
    replicas: 3
    listeners:
      - name: plain
        port: 9092
        type: internal
        tls: false
      - name: tls
        port: 9093
        type: internal
        tls: true
      - name: external
        port: 9094
        type: nodeport
        tls: true
    config:
      # KRaft 模式 (无 Zookeeper)
      process.roles: broker,controller
      # 副本配置
      offsets.topic.replication.factor: 3
      transaction.state.log.replication.factor: 3
      transaction.state.log.min.isr: 2
      default.replication.factor: 3
      min.insync.replicas: 2
      # 日志配置
      log.retention.hours: 168
      log.retention.bytes: 107374182400  # 100GB per partition
      log.segment.bytes: 1073741824      # 1GB
      # 性能配置
      num.partitions: 6
      num.network.threads: 8
      num.io.threads: 16
      socket.send.buffer.bytes: 102400
      socket.receive.buffer.bytes: 102400
      socket.request.max.bytes: 104857600
    storage:
      type: jbod
      volumes:
        - id: 0
          type: persistent-claim
          size: 500Gi
          class: fast-ssd
          deleteClaim: false
    resources:
      requests:
        memory: 4Gi
        cpu: 1000m
      limits:
        memory: 8Gi
        cpu: 2000m
    jvmOptions:
      -Xms: 2048m
      -Xmx: 4096m
    metricsConfig:
      type: jmxPrometheusExporter
      valueFrom:
        configMapKeyRef:
          name: kafka-metrics
          key: kafka-metrics-config.yml
  # Entity Operator (Topic & User 管理)
  entityOperator:
    topicOperator: {}
    userOperator: {}
  # Kafka Exporter (监控)
  kafkaExporter:
    topicRegex: ".*"
    groupRegex: ".*"
```

### 3.2 Topic 定义

```yaml
# 日志 Topic
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: logs-mss
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  partitions: 12
  replicas: 3
  config:
    retention.ms: 604800000        # 7 天
    retention.bytes: 53687091200   # 50GB per partition
    cleanup.policy: delete
    compression.type: snappy
    segment.bytes: 1073741824
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: logs-device
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  partitions: 12
  replicas: 3
  config:
    retention.ms: 604800000
    cleanup.policy: delete
    compression.type: snappy
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: logs-application
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  partitions: 6
  replicas: 3
  config:
    retention.ms: 259200000        # 3 天
    cleanup.policy: delete
---
# 指标 Topic
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: metrics-device
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  partitions: 24
  replicas: 3
  config:
    retention.ms: 86400000         # 1 天
    cleanup.policy: delete
    compression.type: lz4
---
# CDC Topic
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: cdc-events
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  partitions: 6
  replicas: 3
  config:
    retention.ms: 604800000
    cleanup.policy: compact,delete
    min.compaction.lag.ms: 3600000
```

### 3.3 用户认证

```yaml
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaUser
metadata:
  name: telegraf-producer
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  authentication:
    type: scram-sha-512
  authorization:
    type: simple
    acls:
      - resource:
          type: topic
          name: metrics-
          patternType: prefix
        operations:
          - Write
          - Describe
      - resource:
          type: topic
          name: logs-
          patternType: prefix
        operations:
          - Write
          - Describe
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaUser
metadata:
  name: flink-consumer
  namespace: kafka
  labels:
    strimzi.io/cluster: dts-kafka
spec:
  authentication:
    type: scram-sha-512
  authorization:
    type: simple
    acls:
      - resource:
          type: topic
          name: "*"
          patternType: literal
        operations:
          - Read
          - Describe
      - resource:
          type: group
          name: flink-
          patternType: prefix
        operations:
          - Read
```

## 4. Topic 规划

### 4.1 Topic 命名规范

```
{domain}-{type}-{source}[-{version}]

示例:
- logs-mss          # MSS 日志
- logs-device       # 设备日志
- logs-application  # 应用日志
- metrics-device    # 设备指标
- metrics-signal    # 信号系统指标
- cdc-erp-orders    # ERP 工单 CDC
- ai-embeddings     # AI 向量数据
```

### 4.2 Topic 配置策略

| Topic 类型 | 分区数 | 副本数 | 保留策略 | 压缩 |
|-----------|--------|--------|----------|------|
| 日志 (logs-*) | 12 | 3 | 7 天 / 50GB | snappy |
| 指标 (metrics-*) | 24 | 3 | 1 天 / 20GB | lz4 |
| CDC (cdc-*) | 6 | 3 | 7 天 + compact | none |
| AI (ai-*) | 6 | 3 | 3 天 | snappy |

## 5. 生产者配置

### 5.1 高吞吐配置

```properties
# producer.properties
bootstrap.servers=kafka-0:9092,kafka-1:9092,kafka-2:9092

# 序列化
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.ByteArraySerializer

# 批量配置
batch.size=65536
linger.ms=5
buffer.memory=67108864

# 压缩
compression.type=snappy

# 确认
acks=1
retries=3
retry.backoff.ms=100

# 幂等性 (如需 exactly-once)
# enable.idempotence=true
# acks=all
```

### 5.2 可靠性配置

```properties
# 可靠性优先配置
acks=all
retries=2147483647
max.in.flight.requests.per.connection=5
enable.idempotence=true

# 事务支持
transactional.id=dts-producer-1
transaction.timeout.ms=60000
```

## 6. 消费者配置

### 6.1 Flink 消费者

```properties
# consumer.properties for Flink
bootstrap.servers=kafka-0:9092,kafka-1:9092,kafka-2:9092
group.id=flink-log-processor

# 反序列化
key.deserializer=org.apache.kafka.common.serialization.StringDeserializer
value.deserializer=org.apache.kafka.common.serialization.ByteArrayDeserializer

# 消费配置
auto.offset.reset=earliest
enable.auto.commit=false
max.poll.records=500
max.poll.interval.ms=300000

# 会话配置
session.timeout.ms=45000
heartbeat.interval.ms=15000

# 性能
fetch.min.bytes=1
fetch.max.wait.ms=500
fetch.max.bytes=52428800
```

### 6.2 消费者组规划

| 消费者组 | 订阅 Topic | 用途 |
|---------|------------|------|
| flink-log-parser | logs-* | 日志解析 |
| flink-metrics-agg | metrics-* | 指标聚合 |
| seatunnel-iceberg | logs-*, metrics-* | 写入 Iceberg |
| seatunnel-doris | metrics-* | 写入 Doris |
| es-indexer | logs-* | 写入 ES |

## 7. Schema Registry (可选)

### 7.1 部署 Schema Registry

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: schema-registry
  namespace: kafka
spec:
  replicas: 2
  selector:
    matchLabels:
      app: schema-registry
  template:
    metadata:
      labels:
        app: schema-registry
    spec:
      containers:
      - name: schema-registry
        image: confluentinc/cp-schema-registry:7.5.0
        ports:
        - containerPort: 8081
        env:
        - name: SCHEMA_REGISTRY_HOST_NAME
          valueFrom:
            fieldRef:
              fieldPath: status.podIP
        - name: SCHEMA_REGISTRY_KAFKASTORE_BOOTSTRAP_SERVERS
          value: "dts-kafka-kafka-bootstrap:9092"
        - name: SCHEMA_REGISTRY_LISTENERS
          value: "http://0.0.0.0:8081"
```

### 7.2 Avro Schema 示例

```json
{
  "type": "record",
  "name": "DeviceMetric",
  "namespace": "com.dts.aistack.metrics",
  "fields": [
    {"name": "device_id", "type": "string"},
    {"name": "metric_name", "type": "string"},
    {"name": "value", "type": "double"},
    {"name": "timestamp", "type": "long"},
    {"name": "tags", "type": {"type": "map", "values": "string"}},
    {"name": "station", "type": ["null", "string"], "default": null},
    {"name": "line", "type": ["null", "string"], "default": null}
  ]
}
```

## 8. 监控配置

### 8.1 JMX 指标

```yaml
# kafka-metrics-config.yml
apiVersion: v1
kind: ConfigMap
metadata:
  name: kafka-metrics
  namespace: kafka
data:
  kafka-metrics-config.yml: |
    lowercaseOutputName: true
    lowercaseOutputLabelNames: true
    rules:
    # Broker 指标
    - pattern: kafka.server<type=(.+), name=(.+), clientId=(.+), topic=(.+), partition=(.*)><>Value
      name: kafka_server_$1_$2
      type: GAUGE
      labels:
        clientId: "$3"
        topic: "$4"
        partition: "$5"
    # Topic 指标
    - pattern: kafka.server<type=BrokerTopicMetrics, name=(MessagesInPerSec|BytesInPerSec|BytesOutPerSec), topic=(.+)><>Count
      name: kafka_server_brokertopicmetrics_$1_total
      type: COUNTER
      labels:
        topic: "$2"
    # Consumer Group 指标
    - pattern: kafka.server<type=group-coordinator-metrics, name=(.+)><>Value
      name: kafka_server_group_coordinator_$1
      type: GAUGE
```

### 8.2 Kafka Exporter 指标

主要监控指标：
- `kafka_consumergroup_lag` - 消费者延迟
- `kafka_topic_partition_current_offset` - 当前 offset
- `kafka_brokers` - Broker 数量
- `kafka_topic_partitions` - 分区数量

## 9. 运维操作

### 9.1 常用命令

```bash
# 进入 Kafka Pod
kubectl exec -it dts-kafka-kafka-0 -n kafka -- bash

# 查看 Topic 列表
kafka-topics.sh --bootstrap-server localhost:9092 --list

# 创建 Topic
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic test-topic \
  --partitions 6 --replication-factor 3

# 查看 Topic 详情
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic logs-mss

# 查看消费者组
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list

# 查看消费者组延迟
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group flink-log-parser

# 重置 Offset
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group flink-log-parser \
  --topic logs-mss \
  --reset-offsets --to-earliest --execute

# 消费消息 (调试)
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic logs-mss --from-beginning --max-messages 10
```

### 9.2 性能测试

```bash
# 生产者性能测试
kafka-producer-perf-test.sh --topic test-perf \
  --num-records 1000000 \
  --record-size 1024 \
  --throughput -1 \
  --producer-props bootstrap.servers=localhost:9092

# 消费者性能测试
kafka-consumer-perf-test.sh --bootstrap-server localhost:9092 \
  --topic test-perf \
  --messages 1000000
```

## 10. 故障处理

### 10.1 常见问题

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| 消费延迟增加 | 消费者处理慢 | 增加消费者并行度 |
| Broker 磁盘满 | 数据保留过长 | 调整 retention 策略 |
| 分区 Leader 不均 | Broker 重启 | 执行分区再平衡 |
| 生产者超时 | 网络或负载问题 | 增加超时配置 |

### 10.2 分区再平衡

```bash
# 生成再平衡计划
kafka-reassign-partitions.sh --bootstrap-server localhost:9092 \
  --generate \
  --topics-to-move-json-file topics.json \
  --broker-list "0,1,2"

# 执行再平衡
kafka-reassign-partitions.sh --bootstrap-server localhost:9092 \
  --execute \
  --reassignment-json-file reassignment.json

# 验证再平衡
kafka-reassign-partitions.sh --bootstrap-server localhost:9092 \
  --verify \
  --reassignment-json-file reassignment.json
```
