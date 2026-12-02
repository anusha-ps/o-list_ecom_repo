#!/usr/bin/env bash
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs
docker compose exec -T api python -m member3_cloud_dataops.pipeline --trigger cron >> logs/cron.log 2>&1
