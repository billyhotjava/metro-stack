# Apache SeaTunnel 详细设计

## 1. 概述

Apache SeaTunnel 是一个高性能、分布式的数据集成平台，支持流批一体的数据同步。用于替代 Addax，作为平台统一的批量数据集成工具。

### 1.1 选型理由

| 对比项 | Addax | SeaTunnel |
|--------|-------|-----------|
| 架构 | 批量同步 | 流批一体 |
| 引擎 | 单机 | Flink/Spark/Zeta |
| 连接器数量 | ~50+ | ~100+ |
| CDC 支持 | 有限 | 完善 |
| 时序数据库支持 | 较少 | InfluxDB、TDengine、IoTDB 等 |
| K8s 部署 | Job | Operator |

## 2. 部署架构

### 2.1 Kubernetes 部署

```yaml
# SeaTunnel on Kubernetes
apiVersion: apps/v1
kind: Deployment
metadata:
  name: seatunnel-master
  namespace: dts-aistack
spec:
  replicas: 1
  selector:
    matchLabels:
      app: seatunnel-master
  template:
    metadata:
      labels:
        app: seatunnel-master
    spec:
      containers:
      - name: seatunnel
        image: apache/seatunnel:2.3.4
        ports:
        - containerPort: 5801
        env:
        - name: ST_CLUSTER_NAME
          value: "dts-aistack"
        volumeMounts:
        - name: config
          mountPath: /opt/seatunnel/config
        - name: jobs
          mountPath: /opt/seatunnel/jobs
      volumes:
      - name: config
        configMap:
          name: seatunnel-config
      - name: jobs
        persistentVolumeClaim:
          claimName: seatunnel-jobs-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: seatunnel-master
  namespace: dts-aistack
spec:
  selector:
    app: seatunnel-master
  ports:
  - port: 5801
    targetPort: 5801
```

### 2.2 引擎选择

| 引擎 | 适用场景 | 资源占用 |
|------|----------|----------|
| **Zeta** (推荐) | 轻量级同步任务 | 低 |
| Flink | 复杂流处理 | 中 |
| Spark | 大规模批处理 | 高 |

## 3. 连接器配置

### 3.1 支持的时序数据库

```yaml
# InfluxDB Source
source {
  InfluxDB {
    url = "http://influxdb:8086"
    username = "admin"
    password = "password"
    database = "metrics"
    query = "SELECT * FROM device_metrics WHERE time > now() - 1h"
    split.column = "device_id"
    split.num = 4
  }
}

# TDengine Source
source {
  TDengine {
    url = "jdbc:TAOS://tdengine:6030/db"
    username = "root"
    password = "taosdata"
    query = "SELECT * FROM meters WHERE ts > now - 1h"
  }
}

# IoTDB Source
source {
  IoTDB {
    node_urls = "iotdb:6667"
    username = "root"
    password = "root"
    sql = "SELECT * FROM root.sg.device WHERE time > now() - 1h"
  }
}
```

### 3.2 关系数据库 CDC

```yaml
# MySQL CDC Source
source {
  MySQL-CDC {
    hostname = "mysql-server"
    port = 3306
    username = "cdc_user"
    password = "password"
    database-name = "erp_db"
    table-name = "orders"
    server-id = 5400
    startup.mode = "initial"
  }
}

# Oracle CDC Source
source {
  Oracle-CDC {
    hostname = "oracle-server"
    port = 1521
    username = "cdc_user"
    password = "password"
    database-name = "ORCL"
    schema-name = "ERP"
    table-name = "WORK_ORDERS"
  }
}

# SQL Server CDC Source
source {
  SqlServer-CDC {
    hostname = "sqlserver"
    port = 1433
    username = "sa"
    password = "password"
    database-name = "mes_db"
    table-name = "dbo.equipment_status"
  }
}
```

### 3.3 Sink 配置

```yaml
# Kafka Sink
sink {
  Kafka {
    bootstrap.servers = "kafka:9092"
    topic = "ods_device_metrics"
    format = "json"
    semantics = "exactly_once"
  }
}

# Iceberg Sink
sink {
  Iceberg {
    catalog_name = "nessie"
    catalog_type = "nessie"
    uri = "http://nessie:19120/api/v1"
    warehouse = "s3://lakehouse/warehouse"
    namespace = "ods"
    table = "device_metrics"

    iceberg.table.write-format = "parquet"
    iceberg.table.upsert-enabled = true
    iceberg.table.upsert-key = "id,ts"
  }
}

# Doris Sink
sink {
  Doris {
    fenodes = "doris-fe:8030"
    username = "root"
    password = ""
    database = "dws"
    table = "device_metrics_agg"

    doris.config {
      format = "json"
      read_json_by_line = true
    }

    sink.enable-2pc = true
    sink.label-prefix = "seatunnel"
  }
}
```

## 4. 作业配置示例

### 4.1 时序数据同步作业

```hocon
# job/timeseries_sync.conf
env {
  execution.parallelism = 4
  job.mode = "STREAMING"
  checkpoint.interval = 60000
}

source {
  InfluxDB {
    result_table_name = "influx_metrics"
    url = "http://${INFLUXDB_HOST}:8086"
    database = "device_db"
    query = "SELECT * FROM metrics WHERE time > '${START_TIME}'"
  }
}

transform {
  Sql {
    source_table_name = "influx_metrics"
    result_table_name = "transformed_metrics"
    query = """
      SELECT
        device_id,
        metric_name,
        CAST(value AS DOUBLE) as value,
        tags,
        time as ts
      FROM influx_metrics
      WHERE value IS NOT NULL
    """
  }
}

sink {
  Iceberg {
    source_table_name = "transformed_metrics"
    catalog_name = "nessie"
    namespace = "ods"
    table = "device_metrics"
  }
}
```

### 4.2 CDC 同步作业

```hocon
# job/mysql_cdc_sync.conf
env {
  execution.parallelism = 2
  job.mode = "STREAMING"
  checkpoint.interval = 30000
}

source {
  MySQL-CDC {
    result_table_name = "cdc_orders"
    hostname = "${MYSQL_HOST}"
    port = 3306
    username = "${MYSQL_USER}"
    password = "${MYSQL_PASSWORD}"
    database-name = "erp"
    table-name = "work_orders"
    startup.mode = "initial"
  }
}

transform {
  Sql {
    source_table_name = "cdc_orders"
    result_table_name = "enriched_orders"
    query = """
      SELECT
        id,
        order_no,
        device_id,
        order_type,
        status,
        created_at,
        updated_at,
        CURRENT_TIMESTAMP as sync_time,
        __op as cdc_op
      FROM cdc_orders
    """
  }
}

sink {
  Iceberg {
    source_table_name = "enriched_orders"
    catalog_name = "nessie"
    namespace = "ods"
    table = "work_orders"

    iceberg.table.upsert-enabled = true
    iceberg.table.upsert-key = "id"
  }
}
```

### 4.3 Kafka 到 Iceberg 作业

```hocon
# job/kafka_to_iceberg.conf
env {
  execution.parallelism = 4
  job.mode = "STREAMING"
  checkpoint.interval = 60000
}

source {
  Kafka {
    result_table_name = "kafka_logs"
    bootstrap.servers = "kafka:9092"
    topic = "device_logs"
    consumer.group = "seatunnel_iceberg"
    start_mode = "group_offsets"
    format = "json"
    schema = {
      fields {
        device_id = "string"
        log_level = "string"
        message = "string"
        timestamp = "bigint"
      }
    }
  }
}

transform {
  Sql {
    source_table_name = "kafka_logs"
    result_table_name = "partitioned_logs"
    query = """
      SELECT
        device_id,
        log_level,
        message,
        timestamp,
        DATE_FORMAT(FROM_UNIXTIME(timestamp/1000), 'yyyy-MM-dd') as dt
      FROM kafka_logs
    """
  }
}

sink {
  Iceberg {
    source_table_name = "partitioned_logs"
    catalog_name = "nessie"
    namespace = "ods"
    table = "device_logs"

    iceberg.table.write-format = "parquet"
    iceberg.table.partition-spec = "dt"
  }
}
```

## 5. Airflow 集成

### 5.1 SeaTunnel Operator

```python
# dags/operators/seatunnel_operator.py
from airflow.models import BaseOperator
from airflow.utils.decorators import apply_defaults
import subprocess
import os

class SeaTunnelOperator(BaseOperator):
    """
    SeaTunnel 任务 Operator
    """

    @apply_defaults
    def __init__(
        self,
        job_config: str,
        engine: str = "zeta",
        master: str = "local",
        variables: dict = None,
        *args, **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.job_config = job_config
        self.engine = engine
        self.master = master
        self.variables = variables or {}

    def execute(self, context):
        # 构建环境变量
        env = os.environ.copy()
        for key, value in self.variables.items():
            env[key] = str(value)

        # 构建命令
        cmd = [
            "/opt/seatunnel/bin/seatunnel.sh",
            "--config", self.job_config,
            "-e", self.engine,
            "-m", self.master
        ]

        self.log.info(f"Executing SeaTunnel job: {' '.join(cmd)}")

        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            raise Exception(f"SeaTunnel job failed: {result.stderr}")

        self.log.info(f"SeaTunnel job output: {result.stdout}")
        return result.returncode
```

### 5.2 DAG 示例

```python
# dags/seatunnel_sync_dag.py
from airflow import DAG
from airflow.operators.python import PythonOperator
from operators.seatunnel_operator import SeaTunnelOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'dts-aistack',
    'depends_on_past': False,
    'start_date': datetime(2025, 1, 1),
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'seatunnel_timeseries_sync',
    default_args=default_args,
    description='时序数据同步 DAG',
    schedule_interval='*/30 * * * *',  # 每30分钟
    catchup=False,
    tags=['seatunnel', 'etl', 'timeseries'],
) as dag:

    sync_influxdb = SeaTunnelOperator(
        task_id='sync_influxdb_to_iceberg',
        job_config='/opt/seatunnel/jobs/timeseries_sync.conf',
        engine='zeta',
        variables={
            'INFLUXDB_HOST': 'influxdb.customer.local',
            'START_TIME': '{{ ds }}T00:00:00Z'
        }
    )

    sync_mysql_cdc = SeaTunnelOperator(
        task_id='sync_mysql_cdc',
        job_config='/opt/seatunnel/jobs/mysql_cdc_sync.conf',
        engine='zeta',
        variables={
            'MYSQL_HOST': 'mysql.customer.local',
            'MYSQL_USER': '{{ var.value.mysql_user }}',
            'MYSQL_PASSWORD': '{{ var.value.mysql_password }}'
        }
    )

    [sync_influxdb, sync_mysql_cdc]
```

## 6. 监控与运维

### 6.1 指标采集

```yaml
# Prometheus 指标端点
metrics:
  enabled: true
  port: 5802
  path: /metrics
```

### 6.2 日志配置

```xml
<!-- log4j2.xml -->
<Configuration status="WARN">
  <Appenders>
    <Console name="Console" target="SYSTEM_OUT">
      <PatternLayout pattern="%d{yyyy-MM-dd HH:mm:ss.SSS} [%t] %-5level %logger{36} - %msg%n"/>
    </Console>
    <RollingFile name="RollingFile" fileName="/opt/seatunnel/logs/seatunnel.log"
                 filePattern="/opt/seatunnel/logs/seatunnel-%d{yyyy-MM-dd}-%i.log.gz">
      <PatternLayout pattern="%d{yyyy-MM-dd HH:mm:ss.SSS} [%t] %-5level %logger{36} - %msg%n"/>
      <Policies>
        <TimeBasedTriggeringPolicy/>
        <SizeBasedTriggeringPolicy size="100MB"/>
      </Policies>
      <DefaultRolloverStrategy max="30"/>
    </RollingFile>
  </Appenders>
  <Loggers>
    <Root level="INFO">
      <AppenderRef ref="Console"/>
      <AppenderRef ref="RollingFile"/>
    </Root>
  </Loggers>
</Configuration>
```

## 7. 客户适配示例

### 7.1 OSIsoft PI System

```hocon
# 通过 JDBC 连接 PI System
source {
  Jdbc {
    url = "jdbc:pisql://pi-server/piarchive"
    driver = "com.osisoft.jdbc.Driver"
    user = "piuser"
    password = "password"
    query = """
      SELECT
        tag,
        time,
        value,
        status
      FROM picomp2
      WHERE tag IN ('Device1.Current', 'Device1.Voltage')
        AND time BETWEEN '${START_TIME}' AND '${END_TIME}'
    """
    partition_column = "tag"
    partition_num = 4
  }
}
```

### 7.2 Wonderware Historian

```hocon
source {
  Jdbc {
    url = "jdbc:sqlserver://historian-server:1433;databaseName=Runtime"
    driver = "com.microsoft.sqlserver.jdbc.SQLServerDriver"
    user = "historian_user"
    password = "password"
    query = """
      SELECT
        TagName,
        DateTime,
        Value,
        Quality
      FROM History
      WHERE DateTime >= '${START_TIME}'
        AND DateTime < '${END_TIME}'
    """
  }
}
```

## 8. 最佳实践

### 8.1 性能优化

1. **并行度设置**：根据数据量和集群资源合理设置 `execution.parallelism`
2. **批量大小**：调整 sink 的批量写入大小
3. **检查点间隔**：流式作业建议 30-60 秒

### 8.2 容错处理

1. **精确一次语义**：启用 exactly-once 保证
2. **断点续传**：配置 checkpoint 存储
3. **重试策略**：配置合理的重试次数和间隔

### 8.3 安全配置

1. **敏感信息**：使用环境变量或 Secret 管理密码
2. **网络隔离**：限制 SeaTunnel 网络访问范围
3. **审计日志**：记录所有同步任务的执行日志
