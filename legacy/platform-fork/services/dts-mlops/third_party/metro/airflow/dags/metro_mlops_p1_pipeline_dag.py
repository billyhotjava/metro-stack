"""Metro MLOps P1 orchestration DAG template."""

from __future__ import annotations

from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator


with DAG(
    dag_id="metro_mlops_p1_pipeline",
    start_date=datetime(2026, 2, 20),
    schedule=None,
    catchup=False,
    tags=["metro", "mlops", "p1"],
) as dag:
    spark_batch = BashOperator(
        task_id="spark_batch_training",
        bash_command="bash source/dts-mlops/metro/scripts/run-p1-01-spark-batch-training.sh",
    )

    model_registry = BashOperator(
        task_id="model_registry_release_rollback",
        bash_command="bash source/dts-mlops/metro/scripts/run-p1-03-model-registry.sh",
    )

    stream_scoring = BashOperator(
        task_id="flink_stream_scoring",
        bash_command="bash source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh",
    )

    spark_batch >> model_registry >> stream_scoring

