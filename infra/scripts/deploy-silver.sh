#!/usr/bin/env bash
# Deploy silver to a store: migrate the silver database and register every committed
# silver table spec (sources/*/silver-*.yaml, rules/silver/silver-*.yaml) with a connection that owns silver.
# Safe to repeat: an unchanged spec changes nothing; a spec changed only in its links, words or load mode is recorded
# over the held one; any other changed spec is refused.
#
#   bash infra/scripts/deploy-silver.sh <environment-name>      a local test environment
#   bash infra/scripts/deploy-silver.sh <path to deployer.env>  any store, hosted included
#
# A local environment must hold silver (create it with `local-test-stores.py up <name>`).
# Prints table names only, never a connection value.
set -euo pipefail

name="${1:?usage: deploy-silver.sh <environment-name | path to deployer.env>}"
root="$(cd "$(dirname "$0")/../.." && pwd)"
if [[ "$name" == */* ]]; then
  env_file="$name"
else
  env_file="${EDGARTOOLS_LOCAL_TESTS:-$HOME/.local/share/edgartools/local-tests}/environments/$name/owner.env"
fi
[ -f "$env_file" ] || { echo "No environment or connection file named $name" >&2; exit 2; }

set -a; . "$env_file"; set +a
# A file without the data database's URL stops at `silver init`, which names the setting.

cd "$root"
run() { uv run --no-sync bezalel "$@"; }

run silver init --runtime-role silver_runtime >/dev/null
run ark assemble >/dev/null  # the install: the core's specs and every ark's
# Each spec after the tables its build reads (an assignment, so a refused order stops the deploy).
specs="$(run silver order install/sources/*/silver-*.yaml install/rules/silver/silver-*.yaml)"
for spec in $specs; do
  run silver register --runtime-role silver_runtime "$spec" | python3 -c \
    'import json,sys; r=json.load(sys.stdin); print(("created   " if r["created"] else "unchanged " if r["same"] else "recorded  ")+r["table"])'
done
