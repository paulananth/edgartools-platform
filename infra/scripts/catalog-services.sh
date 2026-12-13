#!/usr/bin/env bash
set -euo pipefail

# Start or stop this repository's local OpenMetadata, alone (`stop-catalog`, `start-catalog`) or with sibling AutoOntology (`start`, `stop`).
# Credentials stay in the two private .env files; this script never sources or prints them.

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
. "$repo_root/infra/scripts/config-home.sh"
if [[ -n "${OPENMETADATA_ENV_FILE:-}" ]]; then
  platform_env="$OPENMETADATA_ENV_FILE"
elif [[ -f "$CONFIG_HOME/openmetadata.env" ]]; then
  platform_env="$CONFIG_HOME/openmetadata.env"
else
  platform_env="$repo_root/.env"
fi
auto_root="${AUTO_ONTOLOGY_DIR:-$repo_root/../auto-ontology}"
auto_env="$auto_root/.env"
om_compose="$(bash "$repo_root/infra/openmetadata/compose-file.sh")"
ao_compose="$auto_root/docker-compose.yml"

need_auto() {
  [[ -f "$auto_env" ]] || { echo "missing AutoOntology env: $auto_env" >&2; exit 2; }
  [[ -f "$ao_compose" ]] || { echo "missing AutoOntology compose file" >&2; exit 2; }
}

case "${1:-}" in
  sync-auto)
    need_auto
    : "${CATALOG_OWNER_ENV:?Set the private migration-role environment file path}"
    uv run --no-project --with 'psycopg[binary]' python "$repo_root/skills/auto-ontology/scripts/catalog-readers.py" \
      --config "${CATALOG_SOURCES_CONFIG:-$repo_root/infra/catalog-sources.json}" \
      --owner-env "$CATALOG_OWNER_ENV" \
      --reader-env "${CATALOG_READER_ENV:-$HOME/.local/share/edgartools/auto-ontology/reader.env}" \
      --auto-env "$auto_env"
    docker compose --env-file "$auto_env" -f "$ao_compose" up -d --wait --wait-timeout 180 --no-build --no-deps \
      --force-recreate auto-ontology ingestion-service auto-ontology-frontend
    ;;
  start)
    need_auto
    [[ -f "$platform_env" ]] || { echo "missing platform env" >&2; exit 2; }
    docker compose --env-file "$platform_env" -p edgartools-openmetadata \
      -f "$om_compose" up -d --wait
    docker compose --env-file "$auto_env" -f "$ao_compose" up -d --build
    ;;
  stop)
    need_auto
    [[ -f "$platform_env" ]] || { echo "missing platform env" >&2; exit 2; }
    docker compose --env-file "$auto_env" -f "$ao_compose" down
    docker compose --env-file "$platform_env" -p edgartools-openmetadata \
      -f "$om_compose" down
    ;;
  start-catalog)
    docker compose -p edgartools-openmetadata -f "$om_compose" up -d --wait
    ;;
  stop-catalog)
    docker compose -p edgartools-openmetadata -f "$om_compose" down
    ;;
  *)
    echo "usage: $0 start|stop|sync-auto|start-catalog|stop-catalog" >&2
    exit 2
    ;;
esac
