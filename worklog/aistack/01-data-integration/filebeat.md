# Filebeat 详细设计

## 1. 概述

Filebeat 是 Elastic 开发的轻量级日志采集器，用于采集设备日志、应用日志、系统日志等文本数据。

## 2. 部署架构

```
┌─────────────────────────────────────────────────────────────────┐
│                     Log Collection Architecture                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐           │
│  │ MSS 日志 │  │ 应用日志 │  │ 系统日志 │  │ 审计日志 │           │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘           │
│       │           │           │           │                    │
│       └───────────┴───────────┴───────────┘                    │
│                         │                                       │
│                         ▼                                       │
│              ┌───────────────────┐                              │
│              │     Filebeat      │                              │
│              │  • Harvester      │                              │
│              │  • Processor      │                              │
│              │  • Output         │                              │
│              └─────────┬─────────┘                              │
│                        │                                        │
│           ┌────────────┴────────────┐                          │
│           │                         │                          │
│           ▼                         ▼                          │
│   ┌───────────────┐         ┌───────────────┐                  │
│   │     Kafka     │         │ Elasticsearch │                  │
│   │  (缓冲/流处理) │         │   (直接检索)   │                  │
│   └───────────────┘         └───────────────┘                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3. Kubernetes 部署

### 3.1 DaemonSet 部署

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: filebeat
  namespace: dts-aistack
  labels:
    app: filebeat
spec:
  selector:
    matchLabels:
      app: filebeat
  template:
    metadata:
      labels:
        app: filebeat
    spec:
      serviceAccountName: filebeat
      terminationGracePeriodSeconds: 30
      containers:
      - name: filebeat
        image: docker.elastic.co/beats/filebeat:8.12.0
        args: ["-c", "/etc/filebeat/filebeat.yml", "-e"]
        env:
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        - name: KAFKA_HOSTS
          value: "kafka-0:9092,kafka-1:9092,kafka-2:9092"
        securityContext:
          runAsUser: 0
        resources:
          limits:
            memory: 512Mi
            cpu: 500m
          requests:
            memory: 256Mi
            cpu: 100m
        volumeMounts:
        - name: config
          mountPath: /etc/filebeat
          readOnly: true
        - name: data
          mountPath: /usr/share/filebeat/data
        - name: varlog
          mountPath: /var/log
          readOnly: true
        - name: varlibdockercontainers
          mountPath: /var/lib/docker/containers
          readOnly: true
      volumes:
      - name: config
        configMap:
          name: filebeat-config
      - name: data
        hostPath:
          path: /var/lib/filebeat-data
          type: DirectoryOrCreate
      - name: varlog
        hostPath:
          path: /var/log
      - name: varlibdockercontainers
        hostPath:
          path: /var/lib/docker/containers
```

### 3.2 ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: filebeat-config
  namespace: dts-aistack
data:
  filebeat.yml: |
    filebeat.inputs:
    # 容器日志
    - type: container
      paths:
        - /var/lib/docker/containers/*/*.log
      processors:
        - add_kubernetes_metadata:
            host: ${NODE_NAME}
            matchers:
            - logs_path:
                logs_path: "/var/lib/docker/containers/"

    # 应用日志
    - type: log
      enabled: true
      paths:
        - /var/log/dts-aistack/*.log
      fields:
        log_type: application
      multiline:
        pattern: '^\d{4}-\d{2}-\d{2}'
        negate: true
        match: after

    output.kafka:
      hosts: ["${KAFKA_HOSTS}"]
      topic: "logs_%{[fields.log_type]}"
      partition.round_robin:
        reachable_only: true
      compression: snappy
      required_acks: 1

    logging.level: info
    logging.to_files: true
    logging.files:
      path: /var/log/filebeat
      name: filebeat
      keepfiles: 7
```

## 4. 日志采集配置

### 4.1 MSS 信号系统日志

```yaml
# filebeat-mss.yml
filebeat.inputs:
  # MSS 十六进制日志
  - type: log
    enabled: true
    paths:
      - /var/log/mss/*.log
      - /var/log/mss/**/*.log
    fields:
      log_type: mss
      system: signal
    fields_under_root: true

    # 多行日志合并（十六进制数据块）
    multiline:
      pattern: '^[0-9A-Fa-f]{2}\s'
      negate: true
      match: after
      max_lines: 1000

    # 编码
    encoding: utf-8

    # 文件状态
    close_inactive: 5m
    scan_frequency: 10s
    harvester_buffer_size: 65536

    # 处理器
    processors:
      - add_fields:
          target: ''
          fields:
            station: '${STATION_ID:unknown}'
            line: '${LINE_ID:unknown}'

      - script:
          lang: javascript
          source: |
            function process(event) {
              var msg = event.Get("message");
              // 检测是否为十六进制日志
              if (/^[0-9A-Fa-f]{2}\s/.test(msg)) {
                event.Put("log_format", "hex");
              } else {
                event.Put("log_format", "text");
              }
              return event;
            }
```

### 4.2 设备运行日志

```yaml
# filebeat-device.yml
filebeat.inputs:
  # PLC 日志
  - type: log
    enabled: true
    paths:
      - /var/log/plc/*.log
    fields:
      log_type: device
      device_type: plc
    fields_under_root: true

    # 日志格式解析
    processors:
      - dissect:
          tokenizer: "%{timestamp} [%{level}] %{component}: %{message}"
          field: "message"
          target_prefix: "parsed"

      - timestamp:
          field: parsed.timestamp
          layouts:
            - '2006-01-02 15:04:05.000'
          test:
            - '2025-01-29 10:30:45.123'

  # SCADA 日志
  - type: log
    enabled: true
    paths:
      - /var/log/scada/*.log
    fields:
      log_type: device
      device_type: scada
    fields_under_root: true

    processors:
      - decode_json_fields:
          fields: ["message"]
          target: "scada"
          overwrite_keys: true
```

### 4.3 应用服务日志

```yaml
# filebeat-application.yml
filebeat.inputs:
  # Spring Boot 应用日志
  - type: log
    enabled: true
    paths:
      - /var/log/dts-platform/*.log
      - /var/log/dts-admin/*.log
    fields:
      log_type: application
    fields_under_root: true

    # Java 异常堆栈多行合并
    multiline:
      pattern: '^(\d{4}-\d{2}-\d{2}|\s+at\s|\s+\.\.\.|\s*Caused by:)'
      negate: false
      match: after
      max_lines: 100

    processors:
      - dissect:
          tokenizer: "%{timestamp} %{level} [%{thread}] %{logger} - %{message}"
          field: "message"
          target_prefix: "app"

      - drop_event:
          when:
            regexp:
              app.level: "^(DEBUG|TRACE)$"

  # Python 应用日志
  - type: log
    enabled: true
    paths:
      - /var/log/ai-services/*.log
    fields:
      log_type: ai_service
    fields_under_root: true

    multiline:
      pattern: '^Traceback|^\s+File'
      negate: false
      match: after
```

### 4.4 审计日志

```yaml
# filebeat-audit.yml
filebeat.inputs:
  # 系统审计日志
  - type: log
    enabled: true
    paths:
      - /var/log/audit/audit.log
    fields:
      log_type: audit
      audit_type: system
    fields_under_root: true

    processors:
      - decode_json_fields:
          fields: ["message"]
          target: "audit"
          process_array: false
          max_depth: 2

  # 应用审计日志
  - type: log
    enabled: true
    paths:
      - /var/log/dts-*/audit.log
    fields:
      log_type: audit
      audit_type: application
    fields_under_root: true
```

## 5. 输出配置

### 5.1 Kafka 输出

```yaml
output.kafka:
  # Broker 列表
  hosts: ["kafka-0:9092", "kafka-1:9092", "kafka-2:9092"]

  # Topic 配置 - 按日志类型路由
  topic: "logs_%{[log_type]}"

  # 或使用条件路由
  # topics:
  #   - topic: "logs_mss"
  #     when.equals:
  #       log_type: "mss"
  #   - topic: "logs_device"
  #     when.equals:
  #       log_type: "device"
  #   - topic: "logs_application"
  #     when.equals:
  #       log_type: "application"
  #   - topic: "logs_default"

  # 分区策略
  partition.round_robin:
    reachable_only: true

  # 压缩
  compression: snappy
  compression_level: 4

  # 确认
  required_acks: 1

  # 批量配置
  bulk_max_size: 2048
  bulk_flush_frequency: 5s

  # 重试
  max_retries: 3
  backoff.init: 1s
  backoff.max: 60s

  # TLS (如需要)
  # ssl.enabled: true
  # ssl.certificate_authorities: ["/etc/filebeat/ca.pem"]
  # ssl.certificate: "/etc/filebeat/cert.pem"
  # ssl.key: "/etc/filebeat/key.pem"

  # SASL 认证 (如需要)
  # username: "filebeat"
  # password: "${KAFKA_PASSWORD}"
  # sasl.mechanism: SCRAM-SHA-512
```

### 5.2 Elasticsearch 输出 (备用)

```yaml
output.elasticsearch:
  hosts: ["https://elasticsearch:9200"]
  username: "filebeat"
  password: "${ES_PASSWORD}"

  # 索引配置
  index: "logs-%{[log_type]}-%{+yyyy.MM.dd}"

  # TLS
  ssl.enabled: true
  ssl.certificate_authorities: ["/etc/filebeat/ca.pem"]

  # 批量配置
  bulk_max_size: 50
  worker: 2

  # 索引生命周期
  ilm.enabled: true
  ilm.rollover_alias: "logs"
  ilm.pattern: "{now/d}-000001"
```

## 6. 处理器配置

### 6.1 通用处理器

```yaml
processors:
  # 添加主机信息
  - add_host_metadata:
      when.not.contains.tags: forwarded

  # 添加云元数据 (如在云环境)
  - add_cloud_metadata: ~

  # 添加 Docker 元数据
  - add_docker_metadata:
      host: "unix:///var/run/docker.sock"

  # 添加 Kubernetes 元数据
  - add_kubernetes_metadata:
      host: ${NODE_NAME}
      default_indexers.enabled: false
      default_matchers.enabled: false
      indexers:
        - container:
      matchers:
        - logs_path:
            logs_path: "/var/lib/docker/containers/"

  # 删除不需要的字段
  - drop_fields:
      fields: ["agent.ephemeral_id", "agent.hostname", "agent.id"]
      ignore_missing: true

  # 重命名字段
  - rename:
      fields:
        - from: "host.name"
          to: "hostname"
      ignore_missing: true
      fail_on_error: false
```

### 6.2 日志解析处理器

```yaml
processors:
  # JSON 解析
  - decode_json_fields:
      fields: ["message"]
      target: "json"
      overwrite_keys: true
      expand_keys: true
      add_error_key: true

  # 正则解析
  - dissect:
      tokenizer: "%{timestamp}|%{level}|%{thread}|%{class}|%{message}"
      field: "message"
      target_prefix: ""

  # Grok 解析 (需要 Logstash 模式文件)
  # - script:
  #     lang: javascript
  #     source: |
  #       // 自定义解析逻辑
```

### 6.3 条件处理

```yaml
processors:
  # 条件删除事件
  - drop_event:
      when:
        or:
          - contains:
              message: "health check"
          - contains:
              message: "DEBUG"

  # 条件添加字段
  - add_fields:
      when:
        contains:
          message: "ERROR"
      fields:
        severity: "high"
        alert: true
```

## 7. 模块配置

### 7.1 System 模块

```yaml
filebeat.modules:
  - module: system
    syslog:
      enabled: true
      var.paths: ["/var/log/syslog*", "/var/log/messages*"]
    auth:
      enabled: true
      var.paths: ["/var/log/auth.log*", "/var/log/secure*"]
```

### 7.2 Nginx 模块

```yaml
filebeat.modules:
  - module: nginx
    access:
      enabled: true
      var.paths: ["/var/log/nginx/access.log*"]
    error:
      enabled: true
      var.paths: ["/var/log/nginx/error.log*"]
```

## 8. 高可用配置

### 8.1 Registry 配置

```yaml
filebeat.registry:
  path: /usr/share/filebeat/data/registry
  file_permissions: 0600
  flush: 1s
```

### 8.2 队列配置

```yaml
queue.mem:
  events: 4096
  flush.min_events: 2048
  flush.timeout: 1s

# 或使用磁盘队列 (大数据量)
# queue.disk:
#   max_size: 10GB
#   path: /var/lib/filebeat/diskqueue
```

## 9. 监控配置

```yaml
# 启用监控
monitoring.enabled: true
monitoring.elasticsearch:
  hosts: ["https://elasticsearch:9200"]
  username: "beats_system"
  password: "${BEATS_PASSWORD}"

# HTTP 端点
http.enabled: true
http.host: 0.0.0.0
http.port: 5066
```

## 10. 故障排查

### 10.1 调试命令

```bash
# 测试配置
filebeat test config -c /etc/filebeat/filebeat.yml

# 测试输出连接
filebeat test output -c /etc/filebeat/filebeat.yml

# 运行调试模式
filebeat -e -d "*" -c /etc/filebeat/filebeat.yml

# 查看 Registry
cat /var/lib/filebeat/registry/filebeat/data.json | jq .
```

### 10.2 常见问题

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| 日志重复采集 | Registry 丢失 | 检查 Registry 路径权限 |
| 采集延迟 | 队列满 | 增加队列大小或输出速率 |
| CPU 高 | 正则过于复杂 | 优化处理器配置 |
| 内存高 | 多行日志过长 | 限制 max_lines |
