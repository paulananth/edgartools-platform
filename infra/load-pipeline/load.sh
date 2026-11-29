#!/usr/bin/env bash
# Start a load on the pipeline: the loader image CI built for the newest main commit runs readiness, then the load.
#
#   infra/load-pipeline/load.sh [--plan|--force]                every lane of the load jobs file at once, then the finish, then the mirror's refresh
#   --force: force publish: each load ignores the Change Journal and processes every document of its source again (use a new RUN)
#   infra/load-pipeline/load.sh [--plan] [--finish] <step>...   only those steps, in order
#   infra/load-pipeline/load.sh [--force] --in-lanes <step>...  only those steps, each in its lane, the lanes at once (restart what is left)
#
# The lanes, their steps, order and waits come from the load jobs file in the image: every lane starts, and each step runs when
# the container has the memory for it, with the workers that fit (up to the load jobs file's).
# Runs on this machine's AWS Step Functions Local. It refuses when main's newest commit has no loader image yet (CI has not
# passed on it, or the image is still building), and while another execution runs (one load at a time). It waits, up to
# LOAD_DEADLINE_HOURS (default 2: the operator's window; a miss is reported once and the load goes on), and exits 0 only when the execution succeeded.
# RUN (unset: a fresh label, run-label.sh; set: resumes that load), STORES, CAPTURES, PROVING, LOGS and MANIFESTS pass through to the worker, with load_jobs.py's defaults.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
plan=false finish=false force=false inlanes=false
while [ "${1:-}" = "--plan" ] || [ "${1:-}" = "--finish" ] || [ "${1:-}" = "--force" ] || [ "${1:-}" = "--in-lanes" ]; do
  case "$1" in --plan) plan=true ;; --finish) finish=true ;; --force) force=true ;; --in-lanes) inlanes=true ;; esac
  shift
done
[ "$force" = false ] || [ "$plan" = false ] || { echo "--force makes a publication again: a plan has none to make" >&2; exit 2; }
[ "$plan" = false ] || [ "$finish" = false ] || { echo "--finish writes the links tables: it has no plan" >&2; exit 2; }
[ "$inlanes" = false ] || [ "$#" -gt 0 ] || { echo "--in-lanes names the steps to run" >&2; exit 2; }
if [ "$#" -eq 0 ] && [ "$plan" = false ]; then finish=true; fi  # a load of every lane ends with the finish

commit="$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)"
image="ghcr.io/paulananth/edgartools-platform:loader-sha-${commit}"
docker pull -q "$image" >/dev/null || {
  echo "no loader image for main's commit ${commit:0:8} yet: wait for CI and the Loader image workflow on it" >&2; exit 2; }

export COMMIT="$commit"
export STORES="${STORES:-$HOME/.config/edgartools/hosted}"
export CAPTURES="${CAPTURES:-$HOME/.local/share/edgartools/mdm/captures}"
export PROVING="${PROVING:-$HOME/.local/share/edgartools/mdm/proving}"
export LOGS="${LOGS:-$HOME/.local/share/edgartools/load-logs}"
mkdir -p "$LOGS"
RUN="$(bash "$here/run-label.sh" local)"
export RUN
echo "run: $RUN (resume this load with RUN=$RUN)"
# The run documents (frozen rules, input manifests) sit where worker.env names BOOKKEEPING_MANIFEST_ROOT. A run driven again reads them,
# so the worker mounts that folder at the same path; without it a resumed run's document is "missing".
MANIFESTS="$(sed -n 's/^export BOOKKEEPING_MANIFEST_ROOT=//p' "$STORES/worker.env" 2>/dev/null | tail -1 | tr -d "\"'")"
MANIFESTS="${MANIFESTS#file://}"
case "$MANIFESTS" in /*) ;; *) echo "worker.env in $STORES must set BOOKKEEPING_MANIFEST_ROOT to a local folder" >&2; exit 2 ;; esac
mkdir -p "$MANIFESTS"; export MANIFESTS

endpoint=http://localhost:8083
sfn() { AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local aws stepfunctions --region us-east-1 --endpoint-url "$endpoint" --output json "$@"; }
compose=(docker compose -f "$here/compose.yml")

export ACTIVITY_ARN=pending  # compose reads the worker's variables on any `up`; the real one is set once the emulator answers
"${compose[@]}" up -d stepfunctions >/dev/null
for _ in $(seq 30); do sfn list-activities >/dev/null 2>&1 && break; sleep 1; done
machine="$(sfn list-state-machines | jq -r '.stateMachines[] | select(.name == "edgartools-load") | .stateMachineArn')"
if [ -n "$machine" ]; then
  running="$(sfn list-executions --state-machine-arn "$machine" --status-filter RUNNING | jq -r '.executions | length')"
  [ "$running" = 0 ] || { echo "an execution is still running: one load at a time (Step Functions' own record, no lock file)" >&2; exit 2; }
fi
# A new activity per load: a long poll an older worker still holds would take the task and lose it.
while IFS= read -r old; do
  sfn delete-activity --activity-arn "$old" >/dev/null
done < <(sfn list-activities | jq -r '.activities[] | select(.name | startswith("edgartools-load")) | .activityArn')
ACTIVITY_ARN="$(sfn create-activity --name "edgartools-load-$(date +%Y%m%d%H%M%S)-$$" | jq -r .activityArn)"
export ACTIVITY_ARN
# Every lane starts (the emulator takes no computed value, and a lane queued in the worker times out on its heartbeat): the
# loader admits each step by the memory the container has then, with the workers that fit (`admit` in load_jobs.py).
at_once="$(docker run --rm --network none --entrypoint python "$image" /app/skills/data-operations/scripts/load_jobs.py --lane-count)"
definition="$(sed "s|\${activity}|${ACTIVITY_ARN}|g" "$here/state-machine.asl.json" | jq -c --argjson n "$at_once" '.States["Run lanes"].MaxConcurrency = $n')"
if [ -n "$machine" ]; then
  sfn update-state-machine --state-machine-arn "$machine" --definition "$definition" >/dev/null
else
  machine="$(sfn create-state-machine --name edgartools-load --definition "$definition" \
    --role-arn arn:aws:iam::123456789012:role/edgartools-load | jq -r .stateMachineArn)"
fi
"${compose[@]}" up -d worker exporter >/dev/null

if [ "$#" -gt 0 ]; then
  steps="$(printf '%s\n' "$@" | jq -R 'select(length > 0)' | jq -sc .)"
  input="{\"steps\": ${steps}, \"plan\": ${plan}, \"force\": ${force}, \"finish\": ${finish}}"
  [ "$inlanes" = false ] || input="${input%\}}, \"inlanes\": true}"
else
  steps="every lane"
  input="{\"plan\": ${plan}, \"force\": ${force}, \"finish\": ${finish}}"
fi
input="$(jq -c --arg run "$RUN" '. + {run: $run}' <<< "$input")"
execution="$(sfn start-execution --state-machine-arn "$machine" --input "$input" | jq -r .executionArn)"
echo "started ${execution##*:} on commit ${commit:0:8}: ${at_once} lanes at once, steps ${steps}, plan ${plan}, force ${force}, finish ${finish}, run ${RUN}"
printf 'Load chat execution: %s\n' "$execution"

caffeinate -dimsu -w $$ 2>/dev/null &
deadline=$(( $(date +%s) + ${LOAD_DEADLINE_HOURS:-2} * 3600 )) missed=false  # the operator's window: a miss is reported, never a stop
status=RUNNING
while [ "$status" = RUNNING ]; do
  if [ "$missed" = false ] && [ "$(date +%s)" -ge "$deadline" ]; then
    missed=true
    echo "DEADLINE MISSED: execution ${execution##*:} still runs after ${LOAD_DEADLINE_HOURS:-2} h; it goes on (read each job's time in the state file)" >&2
  fi
  sleep 60
  status="$(sfn describe-execution --execution-arn "$execution" | jq -r .status)" || status=RUNNING  # a missed reading waits a minute
done
echo "execution ${execution##*:} ${status}"
[ "$status" = SUCCEEDED ] || {
  sfn get-execution-history --execution-arn "$execution" --reverse-order --max-results 20 | jq -r '.events[]
    | (.taskFailedEventDetails // .taskTimedOutEventDetails // .executionFailedEventDetails
       // .executionTimedOutEventDetails // .executionAbortedEventDetails // empty) | "\(.error // "-"): \(.cause // "-")"' | head -3
  exit 1; }

# The mirror applies the load's writes now, not at its next interval, and Gold reads them once it returns. A refresh that
# fails leaves the load done: the mirror applies them at its interval.
[ "$plan" = false ] || exit 0
(cd "$here/../.." && uv run --no-sync python skills/data-platform/scripts/exposure/mirror_refresh.py) || true
