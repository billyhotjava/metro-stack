-- Metro stream scoring Flink SQL template (P1-02 baseline)
-- Replace connector options before deployment.

SET 'execution.checkpointing.interval' = '30 s';
SET 'table.exec.state.ttl' = '7 d';
SET 'table.local-time-zone' = 'UTC';

-- Source: signal stream from Kafka
CREATE TABLE metro_signal_source (
  line_id STRING,
  station_id STRING,
  signal_group STRING,
  event_time TIMESTAMP(3),
  feature_json STRING,
  WATERMARK FOR event_time AS event_time - INTERVAL '10' SECOND
) WITH (
  'connector' = 'kafka',
  'topic' = 'metro.signal.stream',
  'properties.bootstrap.servers' = '${KAFKA_BOOTSTRAP}',
  'properties.group.id' = 'metro-flink-scorer',
  'scan.startup.mode' = 'group-offsets',
  'format' = 'json',
  'json.ignore-parse-errors' = 'true'
);

-- Sink: scored windows
CREATE TABLE metro_score_sink (
  window_start TIMESTAMP(3),
  window_end TIMESTAMP(3),
  line_id STRING,
  station_id STRING,
  signal_group STRING,
  score DOUBLE,
  threshold DOUBLE,
  is_alert BOOLEAN,
  model_version STRING,
  threshold_version STRING,
  proctime TIMESTAMP(3)
) WITH (
  'connector' = 'kafka',
  'topic' = 'metro.signal.score',
  'properties.bootstrap.servers' = '${KAFKA_BOOTSTRAP}',
  'format' = 'json'
);

-- Example aggregation placeholder:
-- 1) parse feature_json into vector
-- 2) call UDF for model inference
-- 3) write score + alert decision to sink
INSERT INTO metro_score_sink
SELECT
  window_start,
  window_end,
  line_id,
  station_id,
  signal_group,
  score,
  threshold,
  score >= threshold AS is_alert,
  model_version,
  'static_quantile_q995_from_training' AS threshold_version,
  PROCTIME() AS proctime
FROM (
  SELECT
    window_start,
    window_end,
    line_id,
    station_id,
    signal_group,
    -- TODO: replace with online model UDF inference output
    CAST(0.0 AS DOUBLE) AS score,
    CAST(3.0262163174152383 AS DOUBLE) AS threshold,
    'metro-lstm-ae-v1' AS model_version
  FROM TABLE(
    TUMBLE(
      TABLE metro_signal_source,
      DESCRIPTOR(event_time),
      INTERVAL '1' MINUTE
    )
  )
);

