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
auto_root="${AUTO_ONTOLOGY_DIR:-}"  # AutoOntology's checkout: given, never assumed beside this one
auto_env="$auto_root/.env"
om_compose="$(bash "$repo_root/infra/openmetadata/compose-file.sh")"
ao_compose="$auto_root/docker-compose.yml"
# The checkout's local override (ports on localhost) applies to every start and recreate, as Compose's own default does.
ao_files=(-f "$ao_compose")
[[ -f "$auto_root/docker-compose.override.yml" ]] && ao_files+=(-f "$auto_root/docker-compose.override.yml")
ao_files+=(-f "$repo_root/infra/auto-ontology/compose.yml")  # this platform's settings

need_auto() {
  [[ -n "$auto_root" ]] || { echo "AutoOntology's checkout is not given: set AUTO_ONTOLOGY_DIR" >&2; exit 2; }
  [[ -f "$auto_env" ]] || { echo "missing AutoOntology env: $auto_env" >&2; exit 2; }
  [[ -f "$ao_compose" ]] || { echo "missing AutoOntology compose file" >&2; exit 2; }
}

case "${1:-}" in
  sync-auto)
    need_auto
    CATALOG_OWNER_ENV="${CATALOG_OWNER_ENV:-$CONFIG_HOME/hosted/owner.env}"
    [[ -f "$CATALOG_OWNER_ENV" ]] || { echo "missing owner login file: $CATALOG_OWNER_ENV" >&2; exit 2; }
    sources="${CATALOG_SOURCES_CONFIG:-$repo_root/infra/catalog-sources.json}"
    readers="${CATALOG_READER_ENV:-}"
    [[ -n "$readers" ]] || { echo "the reader login file is not given: set CATALOG_READER_ENV" >&2; exit 2; }
    scripts="$repo_root/skills/auto-ontology/scripts"
    PYTHONPATH="$repo_root" uv run --no-project --with 'psycopg[binary]' --with 'sqlalchemy>=2.0.0' python "$scripts/catalog-readers.py" \
      --config "$sources" --owner-env "$CATALOG_OWNER_ENV" --reader-env "$readers" --auto-env "$auto_env"
    recreate=(docker compose --env-file "$auto_env" "${ao_files[@]}" up -d --wait --wait-timeout 180 --no-build --no-deps --force-recreate)
    "${recreate[@]}" auto-ontology auto-ontology-frontend
    # The ingestion service imports as it starts, so the tables to skip are saved before it.
    uv run --no-project --with 'psycopg[binary]' python "$scripts/catalog-scope.py" \
      --config "$sources" --reader-env "$readers" --auto-env "$auto_env"
    "${recreate[@]}" ingestion-service
    ;;
  reload-app)
    # The app reads its .env again (its model roles, say); the ingestion service is left as it is, since it imports as it starts.
    need_auto
    docker compose --env-file "$auto_env" "${ao_files[@]}" up -d --wait --wait-timeout 180 --no-build --no-deps --force-recreate auto-ontology
    ;;
  start)
    need_auto
    [[ -f "$platform_env" ]] || { echo "missing platform env" >&2; exit 2; }
    docker compose --env-file "$platform_env" -p edgartools-openmetadata \
      -f "$om_compose" up -d --wait
    docker compose --env-file "$auto_env" "${ao_files[@]}" up -d --build
    ;;
  stop)
    need_auto
    [[ -f "$platform_env" ]] || { echo "missing platform env" >&2; exit 2; }
    docker compose --env-file "$auto_env" "${ao_files[@]}" down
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
    echo "usage: $0 start|stop|sync-auto|reload-app|start-catalog|stop-catalog" >&2
    exit 2
    ;;
esac
