#!/usr/bin/env bash
# Run a load on AWS: the loader image the build published to ECR for the newest main commit, on one large Fargate task, driven by
# AWS Step Functions. It only reads that image (the build owns publishing: .github/workflows/loader-image.yml); it copies the
# captures to the bronze bucket and the logins to Secrets Manager,
# applies infra/terraform/load-machine, starts the task and one execution, and stops the task when it ends. The task
# also stops itself after the root's max_hours, should this script or its machine be gone. While it runs, the Mac's load
# monitor (skills/load-monitoring, Grafana) reads the task's exporter, whose port is open to this Mac's address only.
#
#   infra/load-pipeline/aws-load.sh                                  (RUN=<label> resumes a load) every lane at once, then the finish, then the mirror's refresh
#   RUN=<label> infra/load-pipeline/aws-load.sh [--finish] <step>... only those steps, in order
#   RUN=<label> infra/load-pipeline/aws-load.sh --prepare            everything up to the apply: no task, no load
#   RUN=<label> infra/load-pipeline/aws-load.sh --plan <step>...     readiness, then those steps planned, read only: for a changed pipeline
#   RUN=<label> infra/load-pipeline/aws-load.sh --catalog            no load: publish a finished run's quality results and statuses to the catalog
#
# RUN names the load: unset, the script makes a fresh label (run-label.sh: aws-<date>, never one used before, as a cleared store needs);
# set, it resumes that load. It prints the label. `--catalog` needs the finished run's RUN. One load at a time. The load reads captured
# files only: the task holds no provider identity. Nothing a load writes goes to the bucket: the task keeps the run's state file, logs
# and documents on its disk, and the script takes the logs from the task's exporter before it stops the task. When
# the execution ends, each done step's quality results and status are published to the catalog (OpenMetadata on this Mac, which
# the task cannot reach): the catalog's server must be up, else the outcome is a note and `--catalog` publishes it later.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
terraform_root="$here/../terraform/load-machine"
prepare=false finish=false plan=false catalog_only=false
while [ "${1:-}" = "--prepare" ] || [ "${1:-}" = "--finish" ] || [ "${1:-}" = "--plan" ] || [ "${1:-}" = "--catalog" ]; do
  case "$1" in --prepare) prepare=true ;; --finish) finish=true ;; --plan) plan=true ;; --catalog) catalog_only=true ;; esac
  shift
done
for argument; do case "$argument" in -*) echo "unknown option $argument" >&2; exit 2 ;; esac; done
[ "$plan" = false ] || [ "$finish" = false ] || { echo "--finish writes the links tables: it has no plan" >&2; exit 2; }
if [ "$#" -eq 0 ] && [ "$plan" = false ]; then finish=true; fi  # a load of every lane ends with the finish

export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
account=690839588395
[ "$(aws sts get-caller-identity --query Account --output text)" = "$account" ] || { echo "not the platform's AWS account" >&2; exit 2; }
registry="$account.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com"
bucket="edgartools-prod-bronze-$account"
cluster=edgartools-prod-warehouse
name=edgartools-prod-load
config="${CONFIG_HOME:-$HOME/.config/edgartools}"
data="${DATA_HOME:-$HOME/.local/share/edgartools/mdm}"

if [ "$catalog_only" = true ]; then
  : "${RUN:?set RUN to the label of the finished run}"
else
  RUN="$(bash "$here/run-label.sh" aws "$bucket")"
  echo "run: $RUN (resume this load with RUN=$RUN)"
fi
export RUN

# The run's logs (its state file and every step's log) are on this Mac once a load has ended (`pull_logs`); this publishes each
# done step's quality results and status (`--catalog-status`). Never a reason to fail a load.
publish_catalog() {
  (cd "$here/../.." && uv run --no-sync python skills/data-operations/scripts/load_jobs.py --run "$RUN" --catalog-status)
}
if [ "$catalog_only" = true ]; then publish_catalog; exit; fi

[ "$(aws ecs list-tasks --cluster "$cluster" --family "$name" --query 'length(taskArns)' --output text)" = 0 ] || {
  echo "a load task is still running: one load at a time" >&2; exit 2; }

caffeinate -dimsu -w $$ 2>/dev/null &

# The image: main's newest commit, as the build published it to ECR. This script reads it and never builds, copies or pushes one.
commit="$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)"
image="$registry/edgartools-prod-images:loader-sha-${commit}"
aws ecr describe-images --repository-name edgartools-prod-images --image-ids "imageTag=loader-sha-${commit}" >/dev/null 2>&1 || {
  echo "the loader image for main's commit ${commit:0:8} is not in ECR: the build publishes it (the Loader image workflow); infra/load-pipeline/image-status.sh says where it stands" >&2; exit 2; }
aws ecr get-login-password | docker login --username AWS --password-stdin "$registry" >/dev/null
docker pull -q --platform linux/arm64 "$image" >/dev/null || { echo "cannot pull the loader image from ECR" >&2; docker logout "$registry" >/dev/null; exit 2; }
docker logout "$registry" >/dev/null
echo "image: commit ${commit:0:8} is in ECR"

in_image() { docker run --rm --network none --entrypoint python "$image" "$@"; }
jobs=/app/skills/data-operations/scripts/load_jobs.py
lanes="$(in_image "$jobs" --lane-count)"
names="$(in_image "$jobs" --list | awk '{print $3}')"
for step; do  # a name the image does not know is refused before anything is copied or billed
  printf '%s\n' "$names" | grep -qx -- "$step" || { echo "no step named $step in the loader image" >&2; exit 2; }
done

# The captures the load jobs file reads, and no other folder. A folder already copied costs one listing.
folders="$(in_image -c 'import sys; sys.path.insert(0, "/app/skills/data-operations/scripts"); import load_jobs as L
print("\n".join(sorted({d["capture"] for s in L.load_jobs() for d in s.get("deliveries", ())})))')"
while read -r folder; do
  aws s3 sync --only-show-errors --exclude '.DS_Store' --exclude '*/.DS_Store' "$data/captures/$folder" "s3://$bucket/load/captures/$folder"
done <<< "$folders"
echo "captures: in s3://$bucket/load"

[ -f "$terraform_root/backend.hcl" ] || cp "$terraform_root/backend.hcl.example" "$terraform_root/backend.hcl"
tf() { terraform -chdir="$terraform_root" "$@"; }
tf init -input=false -backend-config=backend.hcl >/dev/null
ipv4='^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'
mac="$(curl -fsS --max-time 20 https://checkip.amazonaws.com 2>/dev/null | tr -d '[:space:]' || true)"  # the address AWS sees this Mac at
opening=()
if [[ "$mac" =~ $ipv4 ]]; then opening=(-var "metrics_cidr=$mac/32")
else echo "monitor: this Mac's public address could not be read, so the task's exporter is open to no one" >&2; fi
tf apply -input=false -auto-approve -var "image=$image" -var "run=$RUN" -var "lanes=$lanes" ${opening[@]+"${opening[@]}"} >/dev/null
machine="$(tf output -raw state_machine_arn)"
task_definition="$(tf output -raw task_definition_arn)"
secret="$(tf output -raw secret_arn)"
metrics_group="$(tf output -raw metrics_security_group_id)"
exporter_port="$(tf output -raw exporter_port)"
echo "terraform: applied"

# The logins, each file in base64 under its key. The two settings that name a path on this machine name the task's.
private="$(mktemp -d)"; trap 'rm -rf "$private"' EXIT
CONFIG="$config" python3 - "$private/logins.json" <<'PY'
import base64, json, os, re, sys
from pathlib import Path

config, task = Path(os.environ["CONFIG"]), "/data/home/.config/edgartools"
paths = {"WORKER_ENV": ("BOOKKEEPING_MANIFEST_ROOT", "file:///data/manifests"),
         "MIRROR_ENV": ("MIRROR_SNOWFLAKE_PRIVATE_KEY_PATH", f"{task}/mirror-operator/mirror-operator.p8")}
files = {"OWNER_ENV": "hosted/owner.env", "WORKER_ENV": "hosted/worker.env", "GOVERNANCE_ENV": "hosted/governance.env",
         "READER_ENV": "hosted/reader.env", "MIRROR_ENV": "mirror-operator/mirror-operator.env",
         "MIRROR_KEY": "mirror-operator/mirror-operator.p8"}
held = {}
for key, file in files.items():
    body = (config / file).read_bytes()
    if key in paths:
        setting, value = paths[key]
        text, found = re.subn(rf"(?m)^(export\s+)?{setting}=.*$", lambda m: f"{m.group(1) or ''}{setting}={value}", body.decode())
        if not found:
            raise SystemExit(f"{file} sets no {setting}")
        body = text.encode()
    held[key] = base64.b64encode(body).decode()
Path(sys.argv[1]).write_text(json.dumps(held))
PY
aws secretsmanager put-secret-value --secret-id "$secret" --secret-string "file://$private/logins.json" >/dev/null
rm -rf "$private"
echo "logins: in Secrets Manager"
[ "$prepare" = false ] || { echo "prepared: no task started"; exit 0; }

running="$(aws stepfunctions list-executions --state-machine-arn "$machine" --status-filter RUNNING --query 'length(executions)' --output text)"
[ "$running" = 0 ] || { echo "an execution is still running: one load at a time" >&2; exit 2; }

network="$(aws ec2 describe-subnets --filters 'Name=tag:Name,Values=edgartools-prod-public-*' --query 'join(`,`, Subnets[].SubnetId)' --output text)"
group="$(aws ec2 describe-security-groups --filters Name=group-name,Values=edgartools-prod-ecs-public --query 'SecurityGroups[0].GroupId' --output text)"
task="$(aws ecs run-task --cluster "$cluster" --task-definition "$task_definition" --launch-type FARGATE --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[$network],securityGroups=[$group,$metrics_group],assignPublicIp=ENABLED}" \
  --query 'tasks[0].taskArn' --output text)"
[ "$task" != None ] || { echo "the load task did not start" >&2; exit 1; }
echo "task ${task##*/}: starting"
execution='' result=''
# The load monitor runs in the repository's environment (`uv run`), as its skill does: the system python3 can be too old for it.
monitor() { (cd "$here/../.." && uv run --no-sync python skills/load-monitoring/scripts/monitoring.py target "$@") >/dev/null 2>&1; }
# The run's state file and logs are on the task's disk: they come to this Mac, from the task's exporter, before the task is stopped.
pull_logs() {
  local logs="${LOGS:-$HOME/.local/share/edgartools/load-logs}"
  mkdir -p "$logs"
  if [[ "${address:-}" =~ $ipv4 ]] && curl -fsS --max-time 120 "http://$address:$exporter_port/logs.tar" | tar -x -C "$logs"; then
    logs_taken=true
  else
    echo "logs: could not be taken from the task's exporter: the run's state file is lost with the task" >&2
  fi
}
stop() {  # whatever ends this script: no execution is left waiting, and the task is gone, its logs taken, before it returns
  monitor || echo "monitor: could not point Grafana back at this Mac's exporter: monitoring.py target" >&2
  [ -z "$execution" ] || [ "$result" != RUNNING ] ||
    aws stepfunctions stop-execution --execution-arn "$execution" --cause "the launch script ended" >/dev/null || true
  [ "${logs_taken:-false}" = true ] || pull_logs || true
  aws ecs stop-task --cluster "$cluster" --task "$task" --reason "the load ended" >/dev/null &&
    aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task" && echo "task ${task##*/}: stopped"
}
trap stop EXIT

status() { aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].lastStatus' --output text; }
worker() { aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].containers[?name==`worker`].lastStatus | [0]' --output text; }
polling=PENDING
for _ in $(seq 180); do  # half an hour for the images and the captures: an execution starts only once the worker polls
  polling="$(worker)"
  [ "$polling" = RUNNING ] || [ "$(status)" = STOPPED ] && break
  sleep 10
done
[ "$polling" = RUNNING ] || {
  aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].[stoppedReason, containers[].[name, exitCode, reason]]' >&2
  exit 1; }
echo "task ${task##*/}: running"
# The monitor is never a reason to stop the load: a lookup that fails leaves Grafana reading this Mac's exporter.
eni="$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query \
  'tasks[0].attachments[?type==`ElasticNetworkInterface`] | [0].details[?name==`networkInterfaceId`].value | [0]' --output text || true)"
address="$(aws ec2 describe-network-interfaces --network-interface-ids "$eni" \
  --query 'NetworkInterfaces[0].Association.PublicIp' --output text 2>/dev/null || true)"
if [ "${#opening[@]}" -gt 0 ] && [[ "$address" =~ $ipv4 ]] && monitor "$address:$exporter_port"; then
  echo "monitor: Grafana on this Mac reads the task's exporter (http://127.0.0.1:3001)"
else
  echo "monitor: not running on this Mac (skills/load-monitoring/scripts/monitoring.py up), so nothing reads the task's exporter"
fi

if [ "$#" -gt 0 ]; then
  steps="$(printf '%s\n' "$@" | jq -R 'select(length > 0)' | jq -sc .)"
  input="{\"steps\": ${steps}, \"plan\": ${plan}, \"force\": false, \"finish\": ${finish}}"
else
  steps="every lane"
  input="{\"plan\": ${plan}, \"force\": false, \"finish\": ${finish}}"
fi
input="$(jq -c --arg run "$RUN" '. + {run: $run}' <<< "$input")"
execution="$(aws stepfunctions start-execution --state-machine-arn "$machine" --input "$input" --query executionArn --output text)"
echo "started ${execution##*:} on commit ${commit:0:8}: ${lanes} lanes at once, steps ${steps}, plan ${plan}, finish ${finish}, run ${RUN}"
printf 'Load chat execution: %s\n' "$execution"

result=RUNNING unread=0
while [ "$result" = RUNNING ]; do
  sleep 60
  if result="$(aws stepfunctions describe-execution --execution-arn "$execution" --query status --output text)"; then
    unread=0
  else
    result=RUNNING unread=$((unread + 1))
    [ "$unread" -lt 30 ] || { echo "the execution could not be read for half an hour: stopping the task" >&2; exit 1; }
  fi
  if [ "$result" = RUNNING ] && [ "$(status || echo UNKNOWN)" = STOPPED ]; then
    aws stepfunctions stop-execution --execution-arn "$execution" --cause "the load task stopped" >/dev/null
    result=TASK_STOPPED
  fi
done
echo "execution ${execution##*:} ${result}"
pull_logs
[ "$result" = SUCCEEDED ] || {
  aws stepfunctions get-execution-history --execution-arn "$execution" --reverse-order --max-results 20 | jq -r '.events[]
    | (.taskFailedEventDetails // .taskTimedOutEventDetails // .executionFailedEventDetails
       // .executionTimedOutEventDetails // .executionAbortedEventDetails // empty) | "\(.error // "-"): \(.cause // "-")"' | head -3
  exit 1; }

# The mirror applies the load's writes now, not at its next interval, and Gold reads them once it returns. A refresh that
# fails leaves the load done: the mirror applies them at its interval.
[ "$plan" = false ] || exit 0
(cd "$here/../.." && uv run --no-sync python skills/data-platform/scripts/exposure/mirror_refresh.py) || true
publish_catalog || echo "catalog: the quality results and statuses were not published (is OpenMetadata up?): aws-load.sh --catalog" >&2
