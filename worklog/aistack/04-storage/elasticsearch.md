# Elasticsearch 详细设计

## 1. 概述

Elasticsearch 用于日志全文检索和实时日志查询，与 Filebeat、Flink 集成。

## 2. 部署配置

```yaml
apiVersion: elasticsearch.k8s.elastic.co/v1
kind: Elasticsearch
metadata:
  name: dts-es
  namespace: dts-aistack
spec:
  version: 8.12.0
  nodeSets:
  - name: default
    count: 3
    config:
      node.roles: ["master", "data", "ingest"]
      xpack.security.enabled: true
      xpack.security.transport.ssl.enabled: true
    podTemplate:
      spec:
        containers:
        - name: elasticsearch
          resources:
            requests:
              memory: 4Gi
              cpu: 1
            limits:
              memory: 8Gi
              cpu: 2
    volumeClaimTemplates:
    - metadata:
        name: elasticsearch-data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 200Gi
```

## 3. 索引设计

### 3.1 日志索引模板

```json
PUT _index_template/logs_template
{
  "index_patterns": ["logs-*"],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "logs_policy",
      "index.lifecycle.rollover_alias": "logs"
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" },
        "device_id": { "type": "keyword" },
        "device_name": { "type": "keyword" },
        "line_id": { "type": "keyword" },
        "station_id": { "type": "keyword" },
        "log_level": { "type": "keyword" },
        "log_category": { "type": "keyword" },
        "message": {
          "type": "text",
          "analyzer": "standard",
          "fields": {
            "keyword": { "type": "keyword", "ignore_above": 256 }
          }
        },
        "parsed_fields": { "type": "object", "enabled": true }
      }
    }
  }
}
```

### 3.2 ILM 策略

```json
PUT _ilm/policy/logs_policy
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": {
            "max_size": "50GB",
            "max_age": "1d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "shrink": { "number_of_shards": 1 },
          "forcemerge": { "max_num_segments": 1 }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

## 4. 查询示例

```json
// 日志搜索
GET logs-*/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "message": "error" } }
      ],
      "filter": [
        { "term": { "device_id": "DEV001" } },
        { "range": { "@timestamp": { "gte": "now-1h" } } }
      ]
    }
  },
  "sort": [{ "@timestamp": "desc" }],
  "size": 100
}

// 聚合统计
GET logs-*/_search
{
  "size": 0,
  "aggs": {
    "by_level": {
      "terms": { "field": "log_level" }
    },
    "by_device": {
      "terms": { "field": "device_id", "size": 20 }
    }
  }
}
```

## 5. 监控

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| cluster_health | 集群状态 | != green |
| indices.store.size | 索引大小 | > 80% 磁盘 |
| thread_pool.write.rejected | 写入拒绝 | > 0 |
| jvm.mem.heap_used_percent | JVM 堆使用 | > 85% |
