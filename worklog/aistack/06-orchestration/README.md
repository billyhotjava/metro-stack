# 调度编排层设计

## 1. 概述

Airflow 作为平台的统一调度编排引擎，负责 ETL、数据处理、AI 训练等任务的调度。

## 2. 部署配置

使用 KubernetesExecutor，任务以 Pod 形式运行：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: airflow-webserver
  namespace: dts-aistack
spec:
  replicas: 1
  template:
    spec:
      containers:
      - name: webserver
        image: apache/airflow:2.9.3
        args: ["webserver"]
        env:
        - name: AIRFLOW__CORE__EXECUTOR
          value: "KubernetesExecutor"
        - name: AIRFLOW__DATABASE__SQL_ALCHEMY_CONN
          value: "postgresql://airflow:pass@postgresql:5432/airflow"
```

## 3. DAG 分类

| 类别 | DAG | 调度频率 |
|------|-----|----------|
| ETL | seatunnel_sync_* | 定时/实时 |
| 转换 | dbt_transform_* | 每日 |
| AI | embedding_pipeline | 每10分钟 |
| AI | model_training_* | 手动/周期 |
| 维护 | data_cleanup_* | 每日 |

## 4. 关键 DAG

```python
# dags/ai_pipeline.py
with DAG('ai_knowledge_pipeline', schedule='@daily') as dag:
    parse_docs = PythonOperator(task_id='parse_documents', ...)
    embed_chunks = PythonOperator(task_id='embed_chunks', ...)
    update_graph = PythonOperator(task_id='update_knowledge_graph', ...)

    parse_docs >> embed_chunks >> update_graph
```

详见 [Airflow 详细设计](./airflow.md)
