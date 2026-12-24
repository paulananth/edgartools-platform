#!/usr/bin/env bash
# Recreate the five dropped stores from source. Rules and the mirror are not changed.
set +x
set -eo pipefail
stores=${1:?usage: reinitialize-hosted-stores.sh STORES_FOLDER RUN_ID}
run_id=${2:?usage: reinitialize-hosted-stores.sh STORES_FOLDER RUN_ID}
stores=$(cd "$stores" && pwd -P)
cd "$(dirname "$0")/../.."
export STORES="$stores" STORES_FOLDER="$stores"

progress() {
  uv run --no-sync python - "$stores" "$run_id" "$@" <<'PY'
from pathlib import Path
import sys
from bezalel.hosted_store_clear_progress import record_unit, require_steps_complete, snapshot

folder, run_id, *event = sys.argv[1:]
folder = Path(folder)
if not event:
    require_steps_complete(run_id, ("mirror_suspend", "reset"), folder)
elif len(event) == 1:
    sys.exit(0 if snapshot(run_id, folder)["steps"]["initialize"]["units"].get(event[0]) == "completed" else 1)
else:
    record_unit(run_id, "initialize", *event, folder)
PY
}

run() { uv run --no-sync bezalel "$@"; }
store_step() {
  local store=$1
  shift
  if progress "$store"; then return; fi
  progress "$store" running
  if "$@"; then
    progress "$store" completed
  else
    progress "$store" failed
    return 1
  fi
}
bookkeeping_init() {
  local profiles profile
  run bookkeeping init --runtime-role bookkeeping_control || return
  profiles=$(uv run --no-sync python -c 'from bezalel.workers import PROFILES; print(*PROFILES)') || return
  for profile in $profiles; do
    run bookkeeping grant-profile --profile "$profile" --worker bookkeeping_runtime || return
  done
}

rdm_init() {  # the reference views come from the assembled rules: one per published code set
  run rdm init --runtime-role rdm_runtime && run rdm reference
}

silver_init() {  # the master views read MDM's masters and silver's tables, so they follow both
  bash infra/scripts/deploy-silver.sh "$stores/owner.env" && run mdm views
}

progress
set -a; . "$stores/owner.env"; set +a
store_step mdm run mdm init --application-role mdm_runtime
store_step rdm rdm_init
store_step bookkeeping bookkeeping_init
store_step change_journal run change-journal init --runtime-role change_journal_runtime
store_step silver silver_init

# The schemas just made are the administrator's: the deployment login changes them only once the group owns them.
echo "Next, hand the stores to the deployment group: provision_hosted_store.py --service <pg service> --confirm"

set -a; . "$stores/worker.env"; set +a
uv run --no-sync python scripts/dev/reload_rdm.py --progress-run-id "$run_id"
