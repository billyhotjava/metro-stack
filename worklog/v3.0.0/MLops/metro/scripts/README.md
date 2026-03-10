# scripts

该目录仅保留历史记录占位，不再存放实现代码。

实现代码已迁移到：

- `source/dts-mlops/metro/src/metro_mlops/contracts/validate_xls_contract.py`
- `source/dts-mlops/metro/src/metro_mlops/datasets/build_lstm_ae_dataset.py`
- `source/dts-mlops/metro/src/metro_mlops/models/lstm_autoencoder.py`
- `source/dts-mlops/metro/src/metro_mlops/training/train_lstm_ae.py`
- `source/dts-mlops/metro/src/metro_mlops/scoring/offline_score_alerts.py`
- `source/dts-mlops/metro/src/metro_mlops/spark/build_training_layers.py`
- `source/dts-mlops/metro/src/metro_mlops/flink/simulate_stream_scoring.py`
- `source/dts-mlops/metro/src/metro_mlops/flink/sql/metro_stream_scoring_template.sql`
- `source/dts-mlops/metro/src/metro_mlops/registry/model_registry.py`
- `source/dts-mlops/metro/src/metro_mlops/orchestration/run_p1_pipeline.py`
- `source/dts-mlops/metro/src/metro_mlops/thresholds/threshold_experiment.py`
- `source/dts-mlops/metro/src/metro_mlops/reliability/replay_idempotency.py`
- `source/dts-mlops/metro/src/metro_mlops/security/audit_closure.py`
- `source/dts-mlops/metro/src/metro_mlops/integration/ops_center.py`
- `source/dts-mlops/metro/src/metro_mlops/rollout/capacity_plan.py`
- `source/dts-mlops/metro/src/metro_mlops/rollout/build_traffic_profile.py`
- `source/dts-mlops/metro/src/metro_mlops/thresholds/no_label_tuning.py`
- `source/dts-mlops/metro/src/metro_mlops/thresholds/rolling_no_label_tuning.py`
- `source/dts-mlops/metro/scripts/run-p0-01-baseline.sh`
- `source/dts-mlops/metro/scripts/run-p0-02-dataset-build.sh`
- `source/dts-mlops/metro/scripts/run-p0-03-train-lstm-ae.sh`
- `source/dts-mlops/metro/scripts/run-p0-04-offline-score-alerts.sh`
- `source/dts-mlops/metro/scripts/run-p1-01-spark-batch-training.sh`
- `source/dts-mlops/metro/scripts/run-p1-02-flink-stream-scoring.sh`
- `source/dts-mlops/metro/scripts/run-p1-03-model-registry.sh`
- `source/dts-mlops/metro/scripts/run-p1-04-orchestration.sh`
- `source/dts-mlops/metro/scripts/run-p2-01-threshold-strategy.sh`
- `source/dts-mlops/metro/scripts/run-p2-02-reliability-replay.sh`
- `source/dts-mlops/metro/scripts/run-p2-03-security-audit.sh`
- `source/dts-mlops/metro/scripts/run-p3-01-ops-center-integration.sh`
- `source/dts-mlops/metro/scripts/run-p3-02-rollout-capacity.sh`
- `source/dts-mlops/metro/scripts/run-p3-03-real-traffic-capacity.sh`
- `source/dts-mlops/metro/scripts/run-p3-04-build-real-traffic-profile.sh`
- `source/dts-mlops/metro/scripts/run-p3-05-no-label-tuning.sh`
- `source/dts-mlops/metro/scripts/run-p3-06-rolling-no-label-tuning.sh`
- `source/dts-mlops/metro/scripts/run-p3-07-rolling-tuning-schedule.sh`
- `services/mlops/metro/third_party/flink/submit-metro-stream-job.sh`
- `services/mlops/metro/third_party/airflow/dags/metro_mlops_p1_pipeline_dag.py`
- `services/mlops/metro/third_party/scheduler/cron/metro-rolling-tuning.cron`
- `services/mlops/metro/third_party/scheduler/systemd/metro-rolling-tuning.service`
- `services/mlops/metro/third_party/scheduler/systemd/metro-rolling-tuning.timer`
