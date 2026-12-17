#!/usr/bin/env bash
# Remove the loader's internal files once a load is done: the extract cache (`extracts/`) and the source extract each finished bundle
# kept (`load/<source>/<target>/<run>/bundle-*/manifest/read`, most of the bytes). Everything else stays: the run documents (the frozen
# rules and input manifests at the top of the folder), and every other unit output of a bundle, which the run's quality evidence reads.
#
#   infra/load-pipeline/clean.sh        refuses while an execution runs; load.sh runs it after a load that succeeded
#
# A failed load keeps every file, to resume. MANIFESTS (unset: BOOKKEEPING_MANIFEST_ROOT of worker.env) names the folder.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
if [ -z "${MANIFESTS:-}" ]; then
  . "$here/../scripts/config-home.sh"
  stores="${STORES:-$CONFIG_HOME/hosted}"
  MANIFESTS="$(sed -n 's/^export BOOKKEEPING_MANIFEST_ROOT=//p' "$stores/worker.env" 2>/dev/null | tail -1 | tr -d "\"'")"
  MANIFESTS="${MANIFESTS#file://}"
fi
case "$MANIFESTS" in /*) ;; *) echo "clean: no local manifest folder to clean" >&2; exit 2 ;; esac
[ -d "$MANIFESTS" ] || { echo "clean: $MANIFESTS is not a folder" >&2; exit 2; }

sfn() { AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local aws stepfunctions --region us-east-1 --endpoint-url http://localhost:8083 --output json "$@"; }
machine="$(sfn list-state-machines 2>/dev/null | jq -r '.stateMachines[] | select(.name == "edgartools-load") | .stateMachineArn' 2>/dev/null || true)"
if [ -n "$machine" ]; then
  running="$(sfn list-executions --state-machine-arn "$machine" --status-filter RUNNING | jq -r '.executions | length')"
  [ "$running" = 0 ] || { echo "clean: an execution is still running: its files are in use" >&2; exit 2; }
fi

extracts=0
if [ -d "$MANIFESTS/extracts" ]; then
  extracts="$(find "$MANIFESTS/extracts" -type f -print -delete | wc -l | tr -d ' ')"
fi
reads=0
if [ -d "$MANIFESTS/load" ]; then
  reads="$(find "$MANIFESTS/load" -type d -name read -path '*/bundle-*/manifest/read' -prune -print -exec rm -rf {} + | wc -l | tr -d ' ')"
fi
echo "clean: removed ${extracts} extract files and ${reads} source extracts; run documents and receipts kept"
