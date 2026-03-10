#!/usr/bin/env bash
set -euo pipefail
HIDDEN_SIZE=32 LATENT_SIZE=8 NUM_LAYERS=1 LR=0.001 BIDIRECTIONAL=0 bash source/mlops/metro/scripts/run-p0-03-train-lstm-ae.sh "worklog/v3.0.1/MLops/metro/raw/p0-02/20260222T162136"
