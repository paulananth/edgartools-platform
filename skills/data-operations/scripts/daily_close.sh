#!/usr/bin/env bash
# Close a hosted daily run: publish its quality results and statuses to the catalog, then count each store's rows as the
# diagnostic reader sees them. The counts are exact (`row_counts.py`), read through the store layer, so they serve every
# supported database; a large table is counted by a scan, so close a run once, not in a loop.
#
#   skills/data-operations/scripts/daily_close.sh <run label>               publish, then count
#   skills/data-operations/scripts/daily_close.sh <run label> --counts-only  count only
#
# The reader's connections come from the stores folder's reader.env, sourced in this command only; its values are never
# printed.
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

echo "== row counts (exact, as the reader login)"
(set -a; . "$reader"; set +a; cd "$root" && uv run --no-sync python "$here/row_counts.py")
