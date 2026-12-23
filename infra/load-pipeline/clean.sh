#!/usr/bin/env bash
# Leave only the source files once a load is done: empty every verified bundle folder (`load/<source>/<target>/<run>/bundle-*`: each
# unit's output and receipts) but for its `manifest/quality-<run>.json`, the run's check counts the catalog is told; remove the extract cache (`extracts/`), the preparation readings
# (`load/<source>/<target>/preparation/<n>/`: each `*.reading.json` and its parts; a later load reads the cached answer beside them) and every loader image no container
# uses. The captured source files are elsewhere and untouched; the run documents at the top of the manifest folder stay (a run reads
# them to resume or verify).
#
#   infra/load-pipeline/clean.sh        load.sh runs it when a load succeeds, and it refuses while an execution runs
#
# A bundle whose run stopped is checked first. One that stopped before its input manifest was written has no run, and goes. One that
# holds `documents.json` and an input manifest may have an unfinished run, which only Bookkeeping knows, and stays here:
# `load_jobs.py --clean-stopped`, which load.sh runs first, releases those no unfinished run reads.
# MANIFESTS (unset: BOOKKEEPING_MANIFEST_ROOT of worker.env) names the folder.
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
readings=0
if [ -d "$MANIFESTS/load" ]; then
  preparations() { find "$MANIFESTS/load" -mindepth 5 -maxdepth 5 -path "$MANIFESTS/load/*/*/preparation/*" "$@"; }
  # Each reading goes before its parts, so none is ever left with parts missing; parts a stopped clean left are found by name.
  readings="$(preparations -type f -name '*.reading.json' -print -delete | wc -l | tr -d ' ')"
  preparations -type d -name '*.reading.json.parts' -prune -exec rm -rf {} +
fi
bundles=0 kept=0
if [ -d "$MANIFESTS/load" ]; then
  while IFS= read -r -d '' bundle; do  # a path ends at a NUL: a name may hold a line break
    if [ -e "$bundle/documents.json" ] && ls "$bundle"/manifest/*.json >/dev/null 2>&1; then
      kept=$((kept + 1))
    else
      gone="$(find "$bundle" -type f ! -path "$bundle/manifest/quality-*.json" -print -delete | wc -l)"
      find "$bundle" -depth -type d -empty -delete
      [ "$gone" -eq 0 ] || bundles=$((bundles + 1))
    fi
  done < <(find "$MANIFESTS/load" -type d -name 'bundle-*' -prune -print0)
fi
images=0
while IFS= read -r image; do  # Docker refuses to remove an image a container uses, so the running worker's stays
  if docker image rm "$image" >/dev/null 2>&1; then images=$((images + 1)); fi
done < <(docker image ls --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep ':loader-sha-' || true)
echo "clean: removed ${extracts} extract files, ${readings} preparation readings, the files of ${bundles} bundles and ${images} loader images; run documents kept; ${kept} stopped bundles wait for their run to be finished or abandoned"
