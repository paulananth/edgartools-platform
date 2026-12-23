#!/usr/bin/env bash
# Run again the subpipelines a load gave up on, on main's newest loader image, under a new run label.
#
#   CAPTURES=<folder or s3://...> infra/load-pipeline/restart-failed.sh <run>
#
# It starts as soon as `load.sh` will: while the failed run's load still runs, or main's newest commit has no image
# yet, it waits and tries again. Exit 0: nothing was given up, or the new load succeeded. Exit 2: the wait passed
# RESTART_WAIT_MINUTES (default 180). Any other exit is the new load's own.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
run="${1:?name the run whose failed subpipelines to restart}"
worker="${LOAD_WORKER:-edgartools-load-worker-1}"
# read again at each try: the failed load may still be giving subpipelines up
given_up() {
  docker exec "$worker" python -c 'import sys; sys.path.insert(0, "/app/skills/data-operations/scripts")
import load_jobs
print(*sorted(load_jobs.failed_subpipelines(load_jobs.LOGS / f"chain-{sys.argv[1]}.log")))' "$run"
}
deadline=$(( $(date +%s) + ${RESTART_WAIT_MINUTES:-180} * 60 ))
while true; do
  names="$(given_up)"
  [ -n "$names" ] || { echo "run $run gave up no subpipeline"; exit 0; }
  status=0
  # shellcheck disable=SC2086  # one argument a subpipeline
  env -u RUN bash "$here/load.sh" $names || status=$?
  [ "$status" = 2 ] || exit "$status"  # 2: load.sh could not start yet
  [ "$(date +%s)" -lt "$deadline" ] || { echo "not restarted within the wait: $names" >&2; exit 2; }
  sleep "${RESTART_POLL_SECONDS:-60}"
done
