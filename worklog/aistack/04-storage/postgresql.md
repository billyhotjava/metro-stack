# PostgreSQL 详细设计

## 1. 概述

PostgreSQL 作为平台的核心元数据存储，同时集成 AGE (图数据库) 和 pgvector (向量存储) 扩展。

## 2. 部署架构

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgresql
  namespace: dts-aistack
spec:
  serviceName: postgresql
  replicas: 1
  selector:
    matchLabels:
      app: postgresql
  template:
    metadata:
      labels:
        app: postgresql
    spec:
      containers:
      - name: postgresql
        image: pgvector/pgvector:pg17
        ports:
        - containerPort: 5432
        env:
        - name: POSTGRES_DB
          value: dts_platform
        - name: POSTGRES_USER
          valueFrom:
            secretKeyRef:
              name: postgresql-secret
              key: username
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: postgresql-secret
              key: password
        - name: PGDATA
          value: /var/lib/postgresql/data/pgdata
        volumeMounts:
        - name: data
          mountPath: /var/lib/postgresql/data
        - name: init-scripts
          mountPath: /docker-entrypoint-initdb.d
        resources:
          requests:
            memory: "2Gi"
            cpu: "1"
          limits:
            memory: "4Gi"
            cpu: "2"
      volumes:
      - name: init-scripts
        configMap:
          name: postgresql-init
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      storageClassName: fast-ssd
      resources:
        requests:
          storage: 100Gi
```

## 3. 初始化脚本

```sql
-- init.sql
-- 创建扩展
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 加载 AGE
LOAD 'age';
SET search_path = ag_catalog, "$user", public;

-- 创建数据库
CREATE DATABASE dts_platform;
CREATE DATABASE nessie;
CREATE DATABASE mlflow;

-- 创建用户
CREATE USER dts_app WITH PASSWORD 'secure_password';
CREATE USER dts_readonly WITH PASSWORD 'readonly_password';

-- 授权
GRANT ALL PRIVILEGES ON DATABASE dts_platform TO dts_app;
GRANT CONNECT ON DATABASE dts_platform TO dts_readonly;

-- 切换到 dts_platform
\c dts_platform

-- 创建 Schema
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS ai;
CREATE SCHEMA IF NOT EXISTS graph;
CREATE SCHEMA IF NOT EXISTS vector;

-- 创建扩展
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;

-- 设置搜索路径
ALTER DATABASE dts_platform SET search_path = app, ai, graph, vector, ag_catalog, public;
```

## 4. 表结构设计

### 4.1 应用元数据表

```sql
-- Prompt 模板表
CREATE TABLE ai.prompt_templates (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    version INT NOT NULL DEFAULT 1,
    category VARCHAR(50) NOT NULL,
    description TEXT,
    template TEXT NOT NULL,
    variables JSONB,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(50)
);

CREATE INDEX idx_prompt_category ON ai.prompt_templates(category);
CREATE INDEX idx_prompt_active ON ai.prompt_templates(is_active);

-- Prompt 版本历史
CREATE TABLE ai.prompt_versions (
    id SERIAL PRIMARY KEY,
    prompt_id INT REFERENCES ai.prompt_templates(id),
    version INT NOT NULL,
    template TEXT NOT NULL,
    change_note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(50)
);

-- AI 资产元数据
CREATE TABLE ai.ai_assets (
    id SERIAL PRIMARY KEY,
    asset_type VARCHAR(50) NOT NULL, -- 'knowledge_base', 'model', 'dataset'
    name VARCHAR(200) NOT NULL,
    description TEXT,
    metadata JSONB,
    storage_path VARCHAR(500),
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_asset_type ON ai.ai_assets(asset_type);

-- 模型注册表 (与 MLflow 同步)
CREATE TABLE ai.model_registry (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(200) NOT NULL,
    version VARCHAR(50) NOT NULL,
    base_model VARCHAR(200),
    task_type VARCHAR(50),
    metrics JSONB,
    training_config JSONB,
    artifact_path VARCHAR(500),
    status VARCHAR(20) DEFAULT 'staging',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(model_name, version)
);
```

### 4.2 配置表

```sql
-- 系统配置
CREATE TABLE app.system_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) NOT NULL UNIQUE,
    config_value TEXT,
    value_type VARCHAR(20) DEFAULT 'string',
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- LLM 提供商配置
CREATE TABLE ai.llm_providers (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(50) NOT NULL UNIQUE,
    api_endpoint VARCHAR(500),
    api_key_encrypted TEXT,
    default_model VARCHAR(100),
    config JSONB,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 向量库配置
CREATE TABLE ai.vector_store_config (
    id SERIAL PRIMARY KEY,
    store_name VARCHAR(50) NOT NULL UNIQUE,
    store_type VARCHAR(50) NOT NULL, -- 'pgvector', 'milvus', 'qdrant'
    connection_config JSONB,
    is_default BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true
);
```

## 5. 性能优化

### 5.1 postgresql.conf 配置

```ini
# 内存配置
shared_buffers = 1GB
effective_cache_size = 3GB
maintenance_work_mem = 256MB
work_mem = 64MB

# WAL 配置
wal_buffers = 64MB
checkpoint_completion_target = 0.9
max_wal_size = 2GB

# 并发配置
max_connections = 200
max_parallel_workers = 4
max_parallel_workers_per_gather = 2

# 查询优化
random_page_cost = 1.1
effective_io_concurrency = 200
default_statistics_target = 100

# 日志配置
log_min_duration_statement = 1000
log_checkpoints = on
log_connections = on
log_disconnections = on
```

### 5.2 索引策略

```sql
-- 复合索引
CREATE INDEX idx_prompt_category_active
ON ai.prompt_templates(category, is_active)
WHERE is_active = true;

-- 部分索引
CREATE INDEX idx_assets_active
ON ai.ai_assets(asset_type, status)
WHERE status = 'active';

-- JSONB 索引
CREATE INDEX idx_asset_metadata
ON ai.ai_assets USING gin(metadata);

-- 全文搜索索引
CREATE INDEX idx_prompt_template_fts
ON ai.prompt_templates USING gin(to_tsvector('english', template));
```

## 6. 备份恢复

### 6.1 备份脚本

```bash
#!/bin/bash
# backup.sh
BACKUP_DIR="/backup/postgresql"
DATE=$(date +%Y%m%d_%H%M%S)

# 逻辑备份
pg_dump -h localhost -U postgres -Fc dts_platform > \
  ${BACKUP_DIR}/dts_platform_${DATE}.dump

# 保留最近 7 天
find ${BACKUP_DIR} -name "*.dump" -mtime +7 -delete
```

### 6.2 恢复

```bash
# 恢复数据库
pg_restore -h localhost -U postgres -d dts_platform \
  /backup/postgresql/dts_platform_20250129.dump
```

## 7. 监控

### 7.1 关键指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| pg_stat_activity | 活跃连接数 | > 150 |
| pg_stat_bgwriter | 检查点频率 | > 10/min |
| pg_stat_user_tables | 表膨胀 | > 20% |
| pg_locks | 锁等待 | > 10 |

### 7.2 Prometheus Exporter

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres-exporter
spec:
  template:
    spec:
      containers:
      - name: exporter
        image: prometheuscommunity/postgres-exporter:v0.15.0
        env:
        - name: DATA_SOURCE_NAME
          value: "postgresql://user:password@postgresql:5432/dts_platform?sslmode=disable"
        ports:
        - containerPort: 9187
```
