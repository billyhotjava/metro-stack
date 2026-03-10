# Telegraf 详细设计

## 1. 概述

Telegraf 是 InfluxData 开发的轻量级数据采集 Agent，支持 200+ 输入/输出插件。用于采集设备实时数据，特别是工业协议（OPC UA、MQTT、Modbus）。

## 2. 部署架构

### 2.1 边缘部署模式

```
┌─────────────────────────────────────────────────────────────────┐
│                       Customer Site                              │
│                                                                 │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐           │
│  │   PLC   │  │  SCADA  │  │ Sensors │  │   RTU   │           │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘           │
│       │           │           │           │                    │
│       └───────────┴───────────┴───────────┘                    │
│                         │                                       │
│                         ▼                                       │
│              ┌───────────────────┐                              │
│              │     Telegraf      │  (边缘节点)                   │
│              │   OPC UA/MQTT/    │                              │
│              │   Modbus Client   │                              │
│              └─────────┬─────────┘                              │
│                        │                                        │
└────────────────────────┼────────────────────────────────────────┘
                         │ (加密传输)
                         ▼
              ┌───────────────────┐
              │       Kafka       │
              │  (Platform Side)  │
              └───────────────────┘
```

### 2.2 Kubernetes 部署 (DaemonSet)

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: telegraf
  namespace: dts-aistack
spec:
  selector:
    matchLabels:
      app: telegraf
  template:
    metadata:
      labels:
        app: telegraf
    spec:
      containers:
      - name: telegraf
        image: telegraf:1.29
        env:
        - name: HOSTNAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        volumeMounts:
        - name: config
          mountPath: /etc/telegraf
        - name: varrun
          mountPath: /var/run
      volumes:
      - name: config
        configMap:
          name: telegraf-config
      - name: varrun
        hostPath:
          path: /var/run
```

## 3. 输入插件配置

### 3.1 OPC UA (工业设备)

```toml
# telegraf.conf - OPC UA 配置
[[inputs.opcua]]
  ## OPC UA 服务器地址
  endpoint = "opc.tcp://plc-server:4840"

  ## 安全策略: None, Basic128Rsa15, Basic256, Basic256Sha256
  security_policy = "Basic256Sha256"
  security_mode = "SignAndEncrypt"

  ## 认证方式
  auth_method = "UserName"
  username = "opcua_user"
  password = "${OPCUA_PASSWORD}"

  ## 证书配置 (如需要)
  # certificate = "/etc/telegraf/cert.pem"
  # private_key = "/etc/telegraf/key.pem"

  ## 采集间隔
  interval = "1s"

  ## 连接超时
  connect_timeout = "10s"
  request_timeout = "5s"

  ## 节点配置
  [[inputs.opcua.nodes]]
    name = "current"
    namespace = "2"
    identifier_type = "s"
    identifier = "Device.Current"

  [[inputs.opcua.nodes]]
    name = "voltage"
    namespace = "2"
    identifier_type = "s"
    identifier = "Device.Voltage"

  [[inputs.opcua.nodes]]
    name = "temperature"
    namespace = "2"
    identifier_type = "s"
    identifier = "Device.Temperature"

  [[inputs.opcua.nodes]]
    name = "status"
    namespace = "2"
    identifier_type = "s"
    identifier = "Device.Status"

  ## 节点组 (批量采集)
  [[inputs.opcua.group]]
    name = "signal_system"
    namespace = "2"
    identifier_type = "s"
    nodes = [
      {name="atp_status", identifier="ATP.Status"},
      {name="ato_status", identifier="ATO.Status"},
      {name="ci_status", identifier="CI.Status"},
    ]

  ## 标签
  [inputs.opcua.tags]
    site = "metro_line_1"
    station = "station_001"
```

### 3.2 MQTT (IoT 传感器)

```toml
[[inputs.mqtt_consumer]]
  ## MQTT Broker 地址
  servers = ["tcp://mqtt-broker:1883"]

  ## 订阅主题
  topics = [
    "sensors/+/temperature",
    "sensors/+/vibration",
    "sensors/+/pressure",
    "devices/+/status"
  ]

  ## QoS 等级
  qos = 1

  ## 客户端 ID
  client_id = "telegraf_${HOSTNAME}"

  ## 认证
  username = "telegraf"
  password = "${MQTT_PASSWORD}"

  ## TLS 配置
  # tls_ca = "/etc/telegraf/ca.pem"
  # tls_cert = "/etc/telegraf/cert.pem"
  # tls_key = "/etc/telegraf/key.pem"

  ## 数据格式
  data_format = "json"

  ## JSON 解析配置
  json_time_key = "timestamp"
  json_time_format = "unix_ms"
  json_string_fields = ["device_id", "sensor_type"]

  ## 标签映射
  [[inputs.mqtt_consumer.topic_parsing]]
    topic = "sensors/+/+"
    measurement = "sensor_data"
    tags = "_/device_id/metric_type"
```

### 3.3 Modbus (传统工业设备)

```toml
[[inputs.modbus]]
  ## Modbus 连接
  name = "plc_device"
  slave_id = 1
  timeout = "1s"

  ## TCP 连接
  controller = "tcp://modbus-device:502"

  ## 或 RTU 串口连接
  # controller = "file:///dev/ttyUSB0"
  # baud_rate = 9600
  # data_bits = 8
  # parity = "N"
  # stop_bits = 1

  ## 保持寄存器 (Holding Registers)
  holding_registers = [
    { name = "current",     byte_order = "AB",   data_type = "FLOAT32", scale=1.0,  address = [0,1]},
    { name = "voltage",     byte_order = "AB",   data_type = "FLOAT32", scale=1.0,  address = [2,3]},
    { name = "power",       byte_order = "AB",   data_type = "FLOAT32", scale=1.0,  address = [4,5]},
    { name = "temperature", byte_order = "AB",   data_type = "INT16",   scale=0.1,  address = [6]},
  ]

  ## 输入寄存器 (Input Registers)
  input_registers = [
    { name = "status_code", byte_order = "AB", data_type = "UINT16", address = [0]},
  ]

  ## 线圈 (Coils)
  coils = [
    { name = "running", address = [0]},
    { name = "alarm",   address = [1]},
  ]

  ## 标签
  [inputs.modbus.tags]
    device_type = "plc"
    location = "station_001"
```

### 3.4 SNMP (网络设备)

```toml
[[inputs.snmp]]
  ## SNMP Agent 地址
  agents = ["udp://switch-001:161", "udp://switch-002:161"]

  ## SNMP 版本
  version = 2
  community = "public"

  ## 采集间隔
  interval = "30s"

  ## 系统信息
  [[inputs.snmp.field]]
    name = "uptime"
    oid = "RFC1213-MIB::sysUpTime.0"

  [[inputs.snmp.field]]
    name = "hostname"
    oid = "RFC1213-MIB::sysName.0"
    is_tag = true

  ## 接口表
  [[inputs.snmp.table]]
    name = "interface"
    inherit_tags = ["hostname"]

    [[inputs.snmp.table.field]]
      name = "ifDescr"
      oid = "IF-MIB::ifDescr"
      is_tag = true

    [[inputs.snmp.table.field]]
      name = "ifInOctets"
      oid = "IF-MIB::ifInOctets"

    [[inputs.snmp.table.field]]
      name = "ifOutOctets"
      oid = "IF-MIB::ifOutOctets"
```

## 4. 输出插件配置

### 4.1 Kafka 输出

```toml
[[outputs.kafka]]
  ## Kafka Brokers
  brokers = ["kafka-0:9092", "kafka-1:9092", "kafka-2:9092"]

  ## Topic
  topic = "telegraf_metrics"

  ## 或根据 measurement 动态路由
  # topic_suffix = { keys = ["measurement"], separator = "_" }

  ## 数据格式
  data_format = "json"
  json_timestamp_units = "1ms"

  ## 压缩
  compression_codec = "snappy"

  ## 批量配置
  max_message_bytes = 1000000
  required_acks = -1  # 等待所有副本确认

  ## SASL 认证 (如需要)
  # sasl_mechanism = "SCRAM-SHA-512"
  # sasl_username = "telegraf"
  # sasl_password = "${KAFKA_PASSWORD}"

  ## TLS 配置
  # tls_ca = "/etc/telegraf/ca.pem"
  # tls_cert = "/etc/telegraf/cert.pem"
  # tls_key = "/etc/telegraf/key.pem"
```

### 4.2 InfluxDB 输出 (可选)

```toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "${INFLUXDB_TOKEN}"
  organization = "dts-aistack"
  bucket = "metrics"

  ## 超时配置
  timeout = "5s"

  ## 批量写入
  metric_batch_size = 5000
  metric_buffer_limit = 50000
```

## 5. 数据处理

### 5.1 聚合插件

```toml
## 边缘聚合 - 减少数据传输量
[[aggregators.basicstats]]
  period = "60s"
  drop_original = false
  stats = ["count", "min", "max", "mean", "stdev"]

  ## 只对数值字段聚合
  fieldpass = ["current", "voltage", "temperature", "power"]
```

### 5.2 处理插件

```toml
## 重命名字段
[[processors.rename]]
  [[processors.rename.replace]]
    field = "value"
    dest = "metric_value"

## 添加标签
[[processors.defaults]]
  [processors.defaults.tags]
    env = "production"
    region = "east"

## 单位转换
[[processors.converter]]
  [processors.converter.fields]
    float = ["temperature"]

## 枚举映射
[[processors.enum]]
  [[processors.enum.mapping]]
    field = "status_code"
    dest = "status"
    [processors.enum.mapping.value_mappings]
      0 = "stopped"
      1 = "running"
      2 = "fault"
```

## 6. 高可用配置

### 6.1 故障转移

```toml
## 多输出故障转移
[[outputs.kafka]]
  brokers = ["kafka-primary:9092"]
  topic = "metrics"

  ## 健康检查
  [outputs.kafka.health]
    check_interval = "10s"

[[outputs.kafka]]
  brokers = ["kafka-backup:9092"]
  topic = "metrics"

  ## 仅在主输出失败时使用
  namepass = ["*"]
  [outputs.kafka.health]
    check_interval = "10s"
```

### 6.2 本地缓冲

```toml
## 输出缓冲配置
[agent]
  metric_batch_size = 5000
  metric_buffer_limit = 100000

  ## 刷新间隔
  flush_interval = "10s"
  flush_jitter = "5s"

  ## 收集间隔
  interval = "1s"
  round_interval = true
```

## 7. 监控与运维

### 7.1 内部指标

```toml
## 启用内部指标
[[inputs.internal]]
  collect_memstats = true

  [inputs.internal.tags]
    component = "telegraf"
```

### 7.2 健康检查

```toml
## HTTP 健康检查端点
[[inputs.http_listener_v2]]
  service_address = ":8080"
  path = "/health"
  methods = ["GET"]
  read_timeout = "5s"
  write_timeout = "5s"
```

## 8. 安全配置

### 8.1 Secret 管理

```toml
## 使用环境变量
[[secretstores.os]]
  id = "os"

## 引用 Secret
[[inputs.opcua]]
  password = "@{os:OPCUA_PASSWORD}"
```

### 8.2 TLS 配置

```toml
## 全局 TLS 配置
[agent]
  tls_ca = "/etc/telegraf/ca.pem"
  tls_cert = "/etc/telegraf/cert.pem"
  tls_key = "/etc/telegraf/key.pem"
  insecure_skip_verify = false
```

## 9. 地铁行业配置示例

### 9.1 信号系统采集

```toml
# telegraf-signal-system.conf
[global_tags]
  system = "signal"
  line = "line_1"

[agent]
  interval = "1s"
  round_interval = true
  metric_batch_size = 5000
  metric_buffer_limit = 50000
  flush_interval = "5s"
  hostname = "${HOSTNAME}"

# ATP 系统
[[inputs.opcua]]
  name_override = "atp_metrics"
  endpoint = "opc.tcp://atp-server:4840"
  security_policy = "Basic256Sha256"

  [[inputs.opcua.nodes]]
    name = "speed"
    namespace = "2"
    identifier_type = "s"
    identifier = "ATP.TrainSpeed"

  [[inputs.opcua.nodes]]
    name = "position"
    namespace = "2"
    identifier_type = "s"
    identifier = "ATP.TrainPosition"

  [[inputs.opcua.nodes]]
    name = "brake_status"
    namespace = "2"
    identifier_type = "s"
    identifier = "ATP.BrakeStatus"

  [inputs.opcua.tags]
    subsystem = "atp"

# 联锁系统
[[inputs.opcua]]
  name_override = "ci_metrics"
  endpoint = "opc.tcp://ci-server:4840"

  [[inputs.opcua.group]]
    name = "switch_status"
    namespace = "2"
    identifier_type = "s"
    nodes = [
      {name="switch_001", identifier="CI.Switch.001.Position"},
      {name="switch_002", identifier="CI.Switch.002.Position"},
      {name="switch_003", identifier="CI.Switch.003.Position"},
    ]

  [inputs.opcua.tags]
    subsystem = "ci"

# 输出到 Kafka
[[outputs.kafka]]
  brokers = ["kafka:9092"]
  topic = "signal_metrics"
  data_format = "json"
  compression_codec = "snappy"
```

## 10. 故障排查

### 10.1 调试模式

```bash
# 运行调试模式
telegraf --config telegraf.conf --test

# 查看详细日志
telegraf --config telegraf.conf --debug
```

### 10.2 常见问题

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| OPC UA 连接失败 | 证书问题 | 检查证书配置或使用 None 安全策略 |
| Modbus 超时 | 网络或设备问题 | 增加超时时间，检查网络连通性 |
| Kafka 写入慢 | 批量配置不当 | 调整 batch_size 和 flush_interval |
| 内存占用高 | buffer 过大 | 减小 metric_buffer_limit |
