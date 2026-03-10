#!/usr/bin/env bash
set -euo pipefail
THRESHOLD=2.827840869 MIN_EVENT_WINDOWS=2 MAX_GAP_WINDOWS=0 bash source/mlops/metro/scripts/run-p0-04-offline-score-alerts.sh "worklog/v3.0.0/MLops/metro/raw/p0-02/20260220T161930" "worklog/v3.0.0/MLops/metro/raw/p0-03/20260220T185402"
