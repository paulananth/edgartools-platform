#!/usr/bin/env bash
# Leave only the source files once a load is done: remove every verified bundle folder (`load/<source>/<target>/<run>/bundle-*`: each
# unit's output and receipts), the extract cache (`extracts/`) and every loader image no container
# uses. The captured source files are elsewhere and untouched; the run documents at the top of the manifest folder stay (a run reads
# them to resume or verify).
#
#   infra/load-pipeline/clean.sh        load.sh runs it when a load succeeds, after the catalog status is published (the merge and land
#                                       receipts in a bundle are the evidence it publishes); it refuses while an execution runs
#
# A bundle that still holds its `documents.json` stays: the loader removes that file once the bundle's run is verified, so the run stopped
# and resumes from this folder, whichever load it belongs to. MANIFESTS (unset: BOOKKEEPING_MANIFEST_ROOT of worker.env) names the folder.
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
bundles=0 kept=0
if [ -d "$MANIFESTS/load" ]; then
  while IFS= read -r bundle; do
    if [ -e "$bundle/documents.json" ]; then kept=$((kept + 1)); else rm -rf "$bundle"; bundles=$((bundles + 1)); fi
  done < <(find "$MANIFESTS/load" -type d -name 'bundle-*' -prune)
fi
images=0
while IFS= read -r image; do  # Docker refuses to remove an image a container uses, so the running worker's stays
  if docker image rm "$image" >/dev/null 2>&1; then images=$((images + 1)); fi
done < <(docker image ls --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep ':loader-sha-' || true)
echo "clean: removed ${extracts} extract files and ${bundles} bundle folders, and ${images} loader images; run documents and ${kept} stopped bundles kept"
