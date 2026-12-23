#!/usr/bin/env bash
# Start a load on the pipeline: the loader image the build published for the newest main commit runs readiness, then the load.
#
#   infra/load-pipeline/load.sh [--prerequisites|--force]                every lane of the load jobs file at once, then the finish, then the mirror's refresh
#   --force: force publish: each load ignores the Change Journal and processes every document of its source again (use a new RUN)
#   infra/load-pipeline/load.sh [--prerequisites] [--finish] [--force] <subpipeline>...   only those subpipelines, taken by the lanes at once
#
# The subpipelines and their waits come from the load jobs file in the image: every lane starts and takes the next subpipeline that is ready when
# the container has the memory for it, with the workers that fit (up to the load jobs file's).
# Runs on this machine's AWS Step Functions Local. It refuses when main's newest commit has no loader image yet (the build has not
# finished on it), and while another execution runs (one load at a time). It waits, up to
# LOAD_DEADLINE_HOURS (default 2: the operator's window; a miss is reported once and the load goes on), and exits 0 only when the execution succeeded.
# RUN (unset: a fresh label, run-label.sh; set: resumes that load), STORES, LOGS and MANIFESTS pass through to the worker, with load_jobs.py's defaults; CAPTURES is required.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
prerequisites=false finish=false force=false
while [ "${1:-}" = "--prerequisites" ] || [ "${1:-}" = "--finish" ] || [ "${1:-}" = "--force" ]; do
  case "$1" in --prerequisites) prerequisites=true ;; --finish) finish=true ;; --force) force=true ;; esac
  shift
done
[ "$force" = false ] || [ "$prerequisites" = false ] || { echo "--force makes a publication again: a prerequisite check has none to make" >&2; exit 2; }
[ "$prerequisites" = false ] || [ "$finish" = false ] || { echo "--finish writes the links tables: it has no prerequisite check" >&2; exit 2; }
if [ "$#" -eq 0 ] && [ "$prerequisites" = false ]; then finish=true; fi  # a load of every lane ends with the finish

commit="$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)"
image="ghcr.io/paulananth/edgartools-platform:loader-sha-${commit}"
docker pull -q "$image" >/dev/null || {
  echo "no loader image for main's commit ${commit:0:8} yet: wait for CI and the Loader image workflow on it" >&2; exit 2; }

export COMMIT="$commit"
. "$here/../scripts/config-home.sh"
export STORES="${STORES:-$CONFIG_HOME/hosted}"
export CAPTURES="${CAPTURES:?name the captures place the load reads: a folder or s3://bucket/prefix}"
export LOGS="${LOGS:-$HOME/.local/share/edgartools/load-logs}"
mkdir -p "$LOGS"
export LOAD_LIMITS="${LOAD_LIMITS:-$LOGS/limits.json}"  # the limits the load follows; `load_limits.py` sets them here with no AWS login
case "$LOAD_LIMITS" in
  ssm:*) ;;
  "$LOGS"/*) [ -e "$LOAD_LIMITS" ] || echo '{}' > "$LOAD_LIMITS" ;;
  *) echo "LOAD_LIMITS is ssm:<name> or a file inside $LOGS (the worker sees only that folder)" >&2; exit 2 ;;
esac
RUN="$(bash "$here/run-label.sh")"
export RUN
echo "run: $RUN (resume this load with RUN=$RUN)"
# The run documents (frozen rules, input manifests) sit where worker.env names BOOKKEEPING_MANIFEST_ROOT. A run driven again reads them,
# so the worker mounts that folder at the same path; without it a resumed run's document is "missing".
MANIFESTS="$(sed -n 's/^export BOOKKEEPING_MANIFEST_ROOT=//p' "$STORES/worker.env" 2>/dev/null | tail -1 | tr -d "\"'")"
MANIFESTS="${MANIFESTS#file://}"
case "$MANIFESTS" in /*) ;; *) echo "worker.env in $STORES must set BOOKKEEPING_MANIFEST_ROOT to a local folder" >&2; exit 2 ;; esac
mkdir -p "$MANIFESTS"; export MANIFESTS
# The catalog's address and token (the two keys of openmetadata.env, nothing else) reach the worker, so each bundle publishes its quality
# results; without the file they stay unset and the load logs "not published".
catalog_file="${OPENMETADATA_ENV_FILE:-$CONFIG_HOME/openmetadata.env}"
if [ -f "$catalog_file" ]; then
  for key in OPENMETADATA_URL OPENMETADATA_TOKEN; do
    value="$(sed -n "s/^\(export \)\{0,1\}$key=//p" "$catalog_file" | tail -1 | tr -d "\"'")"
    [ -z "$value" ] || export "$key=$value"
  done
fi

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
# loader admits each subpipeline by the memory the container has then, with the workers that fit (`admit` in load_jobs.py).
# The count reads no delivery, and its container has no network to list the captures place, so it is given an empty folder.
# The limits may state the lanes: it reads their file in the logs folder.
at_once="$(docker run --rm --network none -e LOAD_STORE=hosted -e CAPTURES=/tmp -e LOAD_LIMITS -v "$LOGS:$LOGS:ro" --entrypoint python "$image" /app/skills/data-operations/scripts/load_jobs.py --lane-count)"
definition="$(sed "s|\${activity}|${ACTIVITY_ARN}|g" "$here/state-machine.asl.json" | jq -c --argjson n "$at_once" '.States["Run lanes"].MaxConcurrency = $n')"
if [ -n "$machine" ]; then
  sfn update-state-machine --state-machine-arn "$machine" --definition "$definition" >/dev/null
else
  machine="$(sfn create-state-machine --name edgartools-load --definition "$definition" \
    --role-arn arn:aws:iam::123456789012:role/edgartools-load | jq -r .stateMachineArn)"
fi
"${compose[@]}" up -d worker exporter >/dev/null

if [ "$#" -gt 0 ]; then
  subpipelines="$(printf '%s\n' "$@" | jq -R 'select(length > 0)' | jq -sc .)"
  input="{\"steps\": ${subpipelines}, \"prerequisites\": ${prerequisites}, \"force\": ${force}, \"files\": [], \"finish\": ${finish}}"
else
  subpipelines="every lane"
  input="{\"prerequisites\": ${prerequisites}, \"force\": ${force}, \"files\": [], \"finish\": ${finish}}"
fi
input="$(jq -c --arg run "$RUN" '. + {run: $run}' <<< "$input")"
execution="$(sfn start-execution --state-machine-arn "$machine" --input "$input" | jq -r .executionArn)"
echo "started ${execution##*:} on commit ${commit:0:8}: ${at_once} lanes at once, subpipelines ${subpipelines}, prerequisites ${prerequisites}, force ${force}, finish ${finish}, run ${RUN}"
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
[ "$prerequisites" = false ] || exit 0  # it loaded nothing, so there is nothing to clean
# A finished load cleans up after itself, then tells the catalog, which can take long to answer: each run's check counts and status are
# kept, so `--catalog-status` publishes them now or later.
"${compose[@]}" exec -T worker python /app/skills/data-operations/scripts/load_jobs.py --clean-stopped \
  || echo "stopped loads' bundles not checked, so all are kept: the next load checks them" >&2
bash "$here/clean.sh" || echo "the load succeeded and its files are still there: run infra/load-pipeline/clean.sh" >&2
"${compose[@]}" exec -T worker python /app/skills/data-operations/scripts/load_jobs.py --run "$RUN" --catalog-status \
  || echo "catalog status not published: publish it later with load_jobs.py --run $RUN --catalog-status" >&2
