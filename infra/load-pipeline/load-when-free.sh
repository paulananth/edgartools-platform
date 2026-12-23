#!/usr/bin/env bash
# Run `load.sh` as soon as it can start: while another load runs, or main's newest commit has no loader image yet,
# wait and try again. The arguments are load.sh's; with none, every subpipeline loads its new files, then the finish,
# so what an earlier run gave up on is loaded too.
#
#   CAPTURES=<folder or s3://...> infra/load-pipeline/load-when-free.sh [load.sh arguments]
#
# The load gets a new run label. Exit 2: the wait passed LOAD_WAIT_MINUTES (default 180). Any other exit is load.sh's.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
deadline=$(( $(date +%s) + ${LOAD_WAIT_MINUTES:-180} * 60 ))
while true; do
  status=0
  env -u RUN bash "$here/load.sh" "$@" || status=$?
  [ "$status" = 2 ] || exit "$status"  # 2: load.sh could not start
  [ "$(date +%s)" -lt "$deadline" ] || { echo "not started within the wait" >&2; exit 2; }
  sleep "${LOAD_POLL_SECONDS:-60}"
done
