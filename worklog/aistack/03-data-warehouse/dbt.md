# dbt 详细设计

## 1. 概述

dbt (data build tool) 用于数据转换和建模，负责 ODS → DWD → DWS → ADS 的数据加工流程，同时构建语义层支持 AI 应用。

## 2. 项目结构

```
dts-dbt/
├── dbt_project.yml           # 项目配置
├── profiles/
│   └── profiles.yml          # 连接配置
├── models/
│   ├── staging/              # 暂存层 (对应 ODS)
│   │   ├── stg_device_logs.sql
│   │   ├── stg_device_metrics.sql
│   │   └── _staging.yml
│   ├── intermediate/         # 中间层 (对应 DWD)
│   │   ├── int_device_logs_parsed.sql
│   │   ├── int_device_metrics_enriched.sql
│   │   └── _intermediate.yml
│   ├── marts/                # 集市层 (对应 DWS/ADS)
│   │   ├── core/
│   │   │   ├── dim_devices.sql
│   │   │   ├── dim_stations.sql
│   │   │   └── _core.yml
│   │   ├── metrics/
│   │   │   ├── fct_device_metrics_hourly.sql
│   │   │   ├── fct_alert_daily.sql
│   │   │   └── _metrics.yml
│   │   └── ai/
│   │       ├── ai_knowledge_triples.sql
│   │       ├── ai_sft_dataset.sql
│   │       └── _ai.yml
│   └── semantic/             # 语义层
│       ├── sem_device_health.sql
│       └── _semantic.yml
├── macros/
│   ├── generate_schema_name.sql
│   ├── common_transforms.sql
│   └── ai_helpers.sql
├── tests/
│   ├── assert_positive_values.sql
│   └── assert_unique_combination.sql
├── seeds/
│   ├── device_types.csv
│   ├── alert_levels.csv
│   └── station_mapping.csv
├── snapshots/
│   └── device_status_snapshot.sql
└── analyses/
    └── ad_hoc_queries.sql
```

## 3. 配置文件

### 3.1 dbt_project.yml

```yaml
name: 'dts_aistack'
version: '1.0.0'
config-version: 2

profile: 'dts'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

target-path: "target"
clean-targets:
  - "target"
  - "dbt_packages"

vars:
  # 全局变量
  start_date: '2025-01-01'
  default_database: 'dts_platform'

models:
  dts_aistack:
    # Staging 层 - 读取 Iceberg
    staging:
      +schema: ods
      +materialized: view
      +tags: ['staging', 'iceberg']

    # Intermediate 层 - 写入 Iceberg
    intermediate:
      +schema: dwd
      +materialized: incremental
      +incremental_strategy: merge
      +unique_key: ['id']
      +tags: ['intermediate', 'iceberg']

    # Marts 层 - 写入 Doris
    marts:
      +schema: dws
      +materialized: table
      +tags: ['marts', 'doris']
      core:
        +materialized: table
      metrics:
        +materialized: incremental
        +incremental_strategy: append
      ai:
        +schema: ai
        +materialized: table

    # Semantic 层
    semantic:
      +schema: semantic
      +materialized: view
```

### 3.2 profiles.yml

```yaml
dts:
  target: prod
  outputs:
    # Iceberg 连接 (通过 Trino)
    iceberg:
      type: trino
      method: none
      host: trino
      port: 8080
      user: dbt
      catalog: iceberg
      schema: ods
      threads: 4

    # Doris 连接
    doris:
      type: doris
      host: doris-fe
      port: 9030
      user: root
      password: ""
      database: dws
      threads: 4

    # 生产环境 (多目标)
    prod:
      type: trino
      method: none
      host: trino
      port: 8080
      user: dbt
      catalog: iceberg
      schema: dwd
      threads: 8
```

## 4. Staging 层模型

### 4.1 stg_device_logs.sql

```sql
-- models/staging/stg_device_logs.sql
{{
    config(
        materialized='view',
        tags=['staging', 'logs']
    )
}}

with source as (
    select * from {{ source('iceberg', 'ods_device_logs') }}
),

renamed as (
    select
        log_id,
        device_id,
        log_level,
        message,
        raw_data,
        source_system,
        ingest_time,
        event_time,

        -- 提取日期分区字段
        date(event_time) as event_date,
        hour(event_time) as event_hour

    from source
    where event_time is not null
)

select * from renamed
```

### 4.2 stg_device_metrics.sql

```sql
-- models/staging/stg_device_metrics.sql
{{
    config(
        materialized='view',
        tags=['staging', 'metrics']
    )
}}

with source as (
    select * from {{ source('iceberg', 'ods_device_metrics') }}
),

cleaned as (
    select
        metric_id,
        device_id,
        metric_name,
        metric_value,
        unit,
        tags,
        event_time,
        ingest_time,

        -- 清洗异常值
        case
            when metric_value < -9999 then null
            when metric_value > 99999 then null
            else metric_value
        end as cleaned_value,

        -- 提取日期
        date(event_time) as event_date

    from source
    where metric_value is not null
)

select * from cleaned
```

## 5. Intermediate 层模型

### 5.1 int_device_logs_parsed.sql

```sql
-- models/intermediate/int_device_logs_parsed.sql
{{
    config(
        materialized='incremental',
        unique_key='log_id',
        incremental_strategy='merge',
        partition_by={'field': 'event_date', 'data_type': 'date'},
        tags=['intermediate', 'logs']
    )
}}

with stg_logs as (
    select * from {{ ref('stg_device_logs') }}
    {% if is_incremental() %}
    where event_time > (select max(event_time) from {{ this }})
    {% endif %}
),

dim_devices as (
    select * from {{ ref('dim_devices') }}
),

parsed as (
    select
        l.log_id,
        l.device_id,
        d.device_name,
        d.device_type,
        d.station_id,
        d.station_name,
        d.line_id,
        l.log_level,

        -- 日志分类
        case
            when l.message like '%error%' or l.message like '%ERROR%' then 'ERROR'
            when l.message like '%warn%' or l.message like '%WARN%' then 'WARNING'
            when l.message like '%fault%' or l.message like '%FAULT%' then 'FAULT'
            else 'INFO'
        end as log_category,

        l.message,

        -- 解析结构化字段
        {{ parse_json_field('l.raw_data', 'code') }} as error_code,
        {{ parse_json_field('l.raw_data', 'component') }} as component,

        l.event_time,
        l.event_date,
        l.event_hour

    from stg_logs l
    left join dim_devices d on l.device_id = d.device_id
)

select * from parsed
```

### 5.2 int_device_metrics_enriched.sql

```sql
-- models/intermediate/int_device_metrics_enriched.sql
{{
    config(
        materialized='incremental',
        unique_key='metric_id',
        incremental_strategy='merge',
        tags=['intermediate', 'metrics']
    )
}}

with stg_metrics as (
    select * from {{ ref('stg_device_metrics') }}
    {% if is_incremental() %}
    where event_time > (select max(event_time) from {{ this }})
    {% endif %}
),

dim_devices as (
    select * from {{ ref('dim_devices') }}
),

-- 计算移动统计
windowed as (
    select
        m.*,
        d.device_name,
        d.device_type,
        d.station_id,
        d.line_id,

        -- 移动平均
        avg(m.cleaned_value) over (
            partition by m.device_id, m.metric_name
            order by m.event_time
            rows between 60 preceding and current row
        ) as moving_avg_1h,

        -- 移动标准差
        stddev(m.cleaned_value) over (
            partition by m.device_id, m.metric_name
            order by m.event_time
            rows between 60 preceding and current row
        ) as moving_stddev_1h

    from stg_metrics m
    left join dim_devices d on m.device_id = d.device_id
),

enriched as (
    select
        *,

        -- 异常检测 (3-sigma)
        case
            when moving_stddev_1h > 0
                and abs(cleaned_value - moving_avg_1h) > 3 * moving_stddev_1h
            then true
            else false
        end as is_anomaly,

        -- 异常分数
        case
            when moving_stddev_1h > 0
            then abs(cleaned_value - moving_avg_1h) / moving_stddev_1h
            else 0
        end as anomaly_score

    from windowed
)

select * from enriched
```

## 6. Marts 层模型

### 6.1 fct_device_metrics_hourly.sql

```sql
-- models/marts/metrics/fct_device_metrics_hourly.sql
{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        tags=['marts', 'metrics', 'doris']
    )
}}

with int_metrics as (
    select * from {{ ref('int_device_metrics_enriched') }}
    {% if is_incremental() %}
    where event_time >= date_trunc('hour', current_timestamp - interval '2' hour)
    {% endif %}
),

aggregated as (
    select
        date_trunc('hour', event_time) as event_hour,
        device_id,
        metric_name,
        line_id,
        station_id,

        count(*) as sample_count,
        sum(cleaned_value) as sum_value,
        min(cleaned_value) as min_value,
        max(cleaned_value) as max_value,
        avg(cleaned_value) as avg_value,
        stddev(cleaned_value) as stddev_value,

        sum(case when is_anomaly then 1 else 0 end) as anomaly_count,
        avg(anomaly_score) as avg_anomaly_score

    from int_metrics
    group by 1, 2, 3, 4, 5
)

select * from aggregated
```

### 6.2 AI 语料模型

```sql
-- models/marts/ai/ai_knowledge_triples.sql
{{
    config(
        materialized='table',
        tags=['ai', 'knowledge_graph']
    )
}}

/*
 * 知识三元组提取
 * 用于构建知识图谱
 */

with device_relations as (
    -- 设备-站点关系
    select
        device_id as subject,
        'LOCATED_AT' as predicate,
        station_id as object,
        'device_station' as relation_type
    from {{ ref('dim_devices') }}
    where station_id is not null

    union all

    -- 设备-线路关系
    select
        device_id as subject,
        'BELONGS_TO' as predicate,
        line_id as object,
        'device_line' as relation_type
    from {{ ref('dim_devices') }}
    where line_id is not null
),

fault_relations as (
    -- 故障因果关系 (从历史数据中提取)
    select
        fault_a as subject,
        'CAUSES' as predicate,
        fault_b as object,
        'fault_causality' as relation_type
    from {{ ref('int_fault_correlations') }}
    where correlation_score > 0.7
),

all_triples as (
    select * from device_relations
    union all
    select * from fault_relations
)

select
    {{ dbt_utils.generate_surrogate_key(['subject', 'predicate', 'object']) }} as triple_id,
    subject,
    predicate,
    object,
    relation_type,
    current_timestamp as created_at
from all_triples
```

### 6.3 SFT 训练数据集

```sql
-- models/marts/ai/ai_sft_dataset.sql
{{
    config(
        materialized='table',
        tags=['ai', 'training']
    )
}}

/*
 * SFT 微调数据集
 * 格式: instruction, input, output
 */

with log_diagnosis as (
    -- 日志诊断问答对
    select
        '分析以下设备日志,给出可能的故障原因和建议' as instruction,
        concat(
            '设备: ', device_name, '\n',
            '日志级别: ', log_level, '\n',
            '日志内容: ', message
        ) as input,
        diagnosis_result as output,
        'log_diagnosis' as task_type
    from {{ ref('int_diagnosed_logs') }}
    where diagnosis_result is not null
      and feedback = 'correct'
),

metric_analysis as (
    -- 指标分析问答对
    select
        '分析以下设备指标数据,判断设备状态是否正常' as instruction,
        concat(
            '设备: ', device_name, '\n',
            '指标: ', metric_name, '\n',
            '当前值: ', cast(current_value as varchar), '\n',
            '历史均值: ', cast(avg_value as varchar), '\n',
            '历史标准差: ', cast(stddev_value as varchar)
        ) as input,
        analysis_result as output,
        'metric_analysis' as task_type
    from {{ ref('int_metric_analysis_history') }}
    where analysis_result is not null
),

all_samples as (
    select * from log_diagnosis
    union all
    select * from metric_analysis
)

select
    {{ dbt_utils.generate_surrogate_key(['instruction', 'input']) }} as sample_id,
    instruction,
    input,
    output,
    task_type,
    current_timestamp as created_at
from all_samples
```

## 7. 宏定义

### 7.1 common_transforms.sql

```sql
-- macros/common_transforms.sql

{% macro parse_json_field(column, field) %}
    json_extract_scalar({{ column }}, '$."{{ field }}"')
{% endmacro %}

{% macro safe_divide(numerator, denominator) %}
    case
        when {{ denominator }} = 0 then null
        else {{ numerator }} / {{ denominator }}
    end
{% endmacro %}

{% macro classify_anomaly(value, mean, stddev, threshold=3) %}
    case
        when {{ stddev }} > 0
            and abs({{ value }} - {{ mean }}) > {{ threshold }} * {{ stddev }}
        then true
        else false
    end
{% endmacro %}
```

### 7.2 ai_helpers.sql

```sql
-- macros/ai_helpers.sql

{% macro format_sft_sample(instruction, input, output) %}
    json_object(
        'instruction', {{ instruction }},
        'input', {{ input }},
        'output', {{ output }}
    )
{% endmacro %}

{% macro generate_embedding_text(columns) %}
    concat_ws(' | ', {% for col in columns %}{{ col }}{% if not loop.last %}, {% endif %}{% endfor %})
{% endmacro %}
```

## 8. 测试

### 8.1 Schema 测试

```yaml
# models/intermediate/_intermediate.yml
version: 2

models:
  - name: int_device_logs_parsed
    description: "解析后的设备日志明细"
    columns:
      - name: log_id
        description: "日志唯一标识"
        tests:
          - unique
          - not_null
      - name: device_id
        description: "设备ID"
        tests:
          - not_null
          - relationships:
              to: ref('dim_devices')
              field: device_id
      - name: log_level
        tests:
          - accepted_values:
              values: ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL']
```

### 8.2 自定义测试

```sql
-- tests/assert_metric_range.sql
/*
 * 检查指标值是否在合理范围内
 */
select
    metric_id,
    metric_name,
    cleaned_value
from {{ ref('int_device_metrics_enriched') }}
where metric_name = 'temperature'
  and (cleaned_value < -50 or cleaned_value > 150)
```

## 9. Airflow 集成

### 9.1 dbt Operator

```python
# dags/dbt_transform_dag.py
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.sensors.external_task import ExternalTaskSensor
from datetime import datetime, timedelta

default_args = {
    'owner': 'dts-aistack',
    'depends_on_past': False,
    'start_date': datetime(2025, 1, 1),
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'dbt_daily_transform',
    default_args=default_args,
    description='dbt 每日数据转换',
    schedule_interval='0 2 * * *',  # 每天凌晨2点
    catchup=False,
    tags=['dbt', 'transform'],
) as dag:

    # 等待上游数据就绪
    wait_for_ingestion = ExternalTaskSensor(
        task_id='wait_for_ingestion',
        external_dag_id='seatunnel_daily_sync',
        external_task_id='sync_complete',
        timeout=3600,
    )

    # dbt run - staging
    dbt_run_staging = BashOperator(
        task_id='dbt_run_staging',
        bash_command='cd /opt/dbt && dbt run --select staging --target iceberg',
    )

    # dbt run - intermediate
    dbt_run_intermediate = BashOperator(
        task_id='dbt_run_intermediate',
        bash_command='cd /opt/dbt && dbt run --select intermediate --target iceberg',
    )

    # dbt run - marts
    dbt_run_marts = BashOperator(
        task_id='dbt_run_marts',
        bash_command='cd /opt/dbt && dbt run --select marts --target doris',
    )

    # dbt test
    dbt_test = BashOperator(
        task_id='dbt_test',
        bash_command='cd /opt/dbt && dbt test --target iceberg',
    )

    wait_for_ingestion >> dbt_run_staging >> dbt_run_intermediate >> dbt_run_marts >> dbt_test
```

## 10. 最佳实践

### 10.1 增量处理

```sql
-- 使用 is_incremental() 宏
{% if is_incremental() %}
    where event_time > (select max(event_time) from {{ this }})
{% endif %}
```

### 10.2 分层引用

```
staging → intermediate → marts → semantic
   ↓           ↓            ↓
 source      ref()        ref()
```

### 10.3 文档生成

```bash
# 生成文档
dbt docs generate

# 启动文档服务
dbt docs serve --port 8080
```
