#!/usr/bin/env bash
# Print the path of the OpenMetadata compose file that Docker runs: a copy in a private folder outside every checkout,
# so the containers' recorded compose path survives the deletion of any worktree.
set -euo pipefail

source_file="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/docker-compose.yml"
home="${OPENMETADATA_COMPOSE_HOME:-$HOME/.local/share/edgartools/openmetadata}"
mkdir -p "$home"
cmp -s "$source_file" "$home/docker-compose.yml" || install -m 644 "$source_file" "$home/docker-compose.yml"
echo "$home/docker-compose.yml"
