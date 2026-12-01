#!/usr/bin/env bash
# Run from the repository root; use this script in cron or invoke the module directly.
cd "$(dirname "$0")/.."
python -m member3_cloud_dataops.pipeline
