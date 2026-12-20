#!/usr/bin/env bash
# Publish a hosted run's quality results and statuses to the catalog (OpenMetadata on this Mac). The run's log is in
# CloudWatch and nowhere else: its lines are read into a temporary folder, published from, and removed. Run it after a
# load; the load never depends on it.
#
#   infra/load-pipeline/aws-catalog.sh <run label>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
run="${1:?usage: aws-catalog.sh <run label>}"
logs="$(mktemp -d)"; trap 'rm -rf "$logs"' EXIT
(cd "$here/../.." && uv run --no-project --with boto3 python - "$run" "$logs" <<'PY'
import sys
from pathlib import Path

import boto3

run, logs = sys.argv[1], Path(sys.argv[2])
client = boto3.client("logs", region_name="us-east-1")
pages = client.get_paginator("filter_log_events")
group = "/edgartools/prod/load"
marked = pages.paginate(logGroupName=group, logStreamNamePrefix="keep/", filterPattern=f'"chain-{run}.log: "')
streams = sorted({event["logStreamName"] for page in marked for event in page["events"]})
if not streams:
    raise SystemExit(f"no load task's log holds run {run} (logs are kept 30 days)")
files: dict[str, list[str]] = {}
for page in pages.paginate(logGroupName=group, logStreamNames=streams):
    for event in page["events"]:
        name, found, line = event["message"].partition(": ")
        if found and ".log" in name and " " not in name and name == Path(name).name:  # a line the keeper sent for a log file
            files.setdefault(name, []).append(line)
for name, lines in files.items():
    (logs / name).write_text("\n".join(lines) + "\n")
print(f"run {run}: read {len(files)} log files from CloudWatch")
PY
)
# The documents a task wrote under its own disk are kept in the bucket when it ends: the reader maps their addresses there.
bucket="edgartools-prod-bronze-$(aws sts get-caller-identity --query Account --output text)"
(cd "$here/../.." && BOOKKEEPING_ARTIFACT_MAP="file:///data/manifests=s3://$bucket/load/manifests" LOGS="$logs" CAPTURES="s3://$bucket/load/captures" uv run --no-sync python skills/data-operations/scripts/load_jobs.py --run "$run" --catalog-status)
