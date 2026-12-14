#!/usr/bin/env bash
# Close a hosted daily run: publish its quality results and statuses to the catalog, then read each store's row counts
# as the diagnostic reader sees them. The counts are the planner's live-row estimates (pg_stat_user_tables), read in one
# query; they are estimates, labelled as such, and never a scan of a business table.
#
#   skills/data-operations/scripts/daily_close.sh <run label>               publish, then count
#   skills/data-operations/scripts/daily_close.sh <run label> --counts-only  count only
#
# The reader's connection is read from the stores folder's reader.env (DATA_URL, CONTROL_URL, CONFIG_URL), sourced in this
# command only; its values are never printed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
run="${1:?usage: daily_close.sh <run label> [--counts-only]}"
counts_only="${2:-}"
reader="${EDGARTOOLS_READER_ENV:-$HOME/.config/edgartools/hosted/reader.env}"

if [ "$counts_only" != "--counts-only" ]; then
  echo "== catalog: $run"
  bash "$root/infra/load-pipeline/aws-catalog.sh" "$run"
fi

echo "== row counts (estimates from the planner, as the reader login)"
(set -a; . "$reader"; set +a; cd "$root" && uv run --no-project --with psycopg2-binary python - <<'PY'
import os
import psycopg2

stores = {"DATA_URL": "data", "CONTROL_URL": "control", "CONFIG_URL": "config"}
for variable, database in stores.items():
    with psycopg2.connect(os.environ[variable]) as connection, connection.cursor() as cursor:
        cursor.execute("""
            SELECT schemaname, relname, n_live_tup
            FROM pg_stat_user_tables
            WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
            ORDER BY schemaname, relname
        """)
        rows = cursor.fetchall()
        total = sum(count for _, _, count in rows)
        print(f"{database}: {len(rows)} tables, about {total:,} rows")
        for schema, table, count in rows:
            print(f"  {schema}.{table}: about {count:,}")
PY
)
