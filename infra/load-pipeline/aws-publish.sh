#!/usr/bin/env bash
# Publish to AWS what the hosted load reads: the captures the load jobs file names, to the bronze bucket's load/captures,
# and the logins, to the load's secret in Secrets Manager. Run when either changes, never as part of a load.
#
#   infra/load-pipeline/aws-publish.sh captures | logins
#
# CONFIG_HOME names the logins' folder and DATA_HOME the folder that holds `captures/`, on the machine that publishes.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
what="${1:-}"
[ "$what" = captures ] || [ "$what" = logins ] || { echo "usage: aws-publish.sh captures | logins" >&2; exit 2; }

export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
account=690839588395
[ "$(aws sts get-caller-identity --query Account --output text)" = "$account" ] || { echo "not the platform's AWS account" >&2; exit 2; }
bucket="edgartools-prod-bronze-$account"
config="${CONFIG_HOME:-$HOME/.config/edgartools}"
data="${DATA_HOME:-$HOME/.local/share/edgartools/mdm}"

if [ "$what" = captures ]; then
  # The captures the load jobs file reads, and no other folder. Each is checked before it is copied: the two listings are
  # compared, and only a file the bucket lacks, or holds at another size, is copied (a capture is immutable; its receipts
  # file grows). A folder is complete once the bucket holds its receipts, so they are copied after every file they name.
  private="$(mktemp -d)"; trap 'rm -rf "$private"' EXIT
  (cd "$here/../.." && CAPTURES="$data/captures" uv run --no-project --with pyyaml python -c 'import sys; sys.path.insert(0, "skills/data-operations/scripts"); import load_jobs as L
print("\n".join(sorted({d["capture"] for s in L.load_jobs() for d in s.get("deliveries", ())})))') > "$private/folders"
  while read -r folder; do
    copy=(aws s3 sync --size-only --exclude '.DS_Store' --exclude '*/.DS_Store' "$data/captures/$folder" "s3://$bucket/load/captures/$folder")
    "${copy[@]}" --dryrun < /dev/null > "$private/missing"
    count="$(grep -c . "$private/missing" || true)"
    if [ "$count" = 0 ]; then echo "captures: $folder: the bucket holds it"; continue; fi
    echo "captures: $folder: copying $count files"
    "${copy[@]}" --exclude 'receipts.jsonl' --only-show-errors < /dev/null
    "${copy[@]}" --only-show-errors < /dev/null
  done < "$private/folders"
  echo "captures: in s3://$bucket/load"
  exit 0
fi

# The logins, each file in base64 under its key. The settings that name a place name the task's: the run documents' bucket (the Mac reads them from there), the folder the load works in, and the mirror key's path.
private="$(mktemp -d)"; trap 'rm -rf "$private"' EXIT
CONFIG="$config" BUCKET="$bucket" python3 - "$private/logins.json" <<'PY'
import base64, json, os, re, sys
from pathlib import Path

config, task = Path(os.environ["CONFIG"]), "/data/home/.config/edgartools"
paths = {"WORKER_ENV": [("BOOKKEEPING_MANIFEST_ROOT", f"s3://{os.environ['BUCKET']}/load/manifests", True),
                        ("BOOKKEEPING_WORK_FOLDER", "/data/manifests", False)],
         "MIRROR_ENV": [("MIRROR_SNOWFLAKE_PRIVATE_KEY_PATH", f"{task}/mirror-operator/mirror-operator.p8", True)]}
files = {"OWNER_ENV": "hosted/owner.env", "WORKER_ENV": "hosted/worker.env", "GOVERNANCE_ENV": "hosted/governance.env",
         "READER_ENV": "hosted/reader.env", "MIRROR_ENV": "mirror-operator/mirror-operator.env",
         "MIRROR_KEY": "mirror-operator/mirror-operator.p8"}
held = {}
for key, file in files.items():
    body = (config / file).read_bytes()
    for setting, value, held_already in paths.get(key, ()):
        text, found = re.subn(rf"(?m)^(export\s+)?{setting}=.*$", lambda m: f"{m.group(1) or ''}{setting}={value}", body.decode())
        if not found and held_already:
            raise SystemExit(f"{file} sets no {setting}")
        body = (text if found else text.rstrip("\n") + f"\nexport {setting}={value}\n").encode()
    held[key] = base64.b64encode(body).decode()
Path(sys.argv[1]).write_text(json.dumps(held))
PY
aws secretsmanager put-secret-value --secret-id edgartools-prod-load/logins --secret-string "file://$private/logins.json" >/dev/null
echo "logins: in Secrets Manager"
