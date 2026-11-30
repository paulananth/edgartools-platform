#!/usr/bin/env bash
# Print a load's run label: RUN when it is set (resuming that load), else a fresh label no earlier load used,
# `<kind>-<YYYYMMDD in ET>` with `-2`, `-3` ... when that day's label is taken. A label is taken when its state file is in the
# logs folder (a load's logs come to this Mac when it ends).
#
#   infra/load-pipeline/run-label.sh aws
#   infra/load-pipeline/run-label.sh local
set -euo pipefail
kind="${1:?usage: run-label.sh aws | local}"
if [ -n "${RUN:-}" ]; then echo "$RUN"; exit 0; fi
logs="${LOGS:-$HOME/.local/share/edgartools/load-logs}"
day="${RUN_LABEL_DATE:-$(TZ=America/New_York date +%Y%m%d)}"

taken() { [ -e "$logs/chain-$1.log" ]; }

label="$kind-$day" number=1
while taken "$label"; do number=$((number + 1)); label="$kind-$day-$number"; done
echo "$label"
