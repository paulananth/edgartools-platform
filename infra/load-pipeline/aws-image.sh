#!/usr/bin/env bash
# Point the hosted load machine at the loader image of a main commit, and change nothing else: a new revision of the load
# task definition with each container's image replaced, and the run state machine pointed at that revision. No Terraform:
# a new source, a rule or a fix changes the image only. Use aws-deploy.sh when the machine itself (roles, networks,
# secrets, sizes) changes.
#
#   infra/load-pipeline/aws-image.sh <main commit, 40 characters>
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
account=690839588395
[ "$(aws sts get-caller-identity --query Account --output text)" = "$account" ] || { echo "not the platform's AWS account" >&2; exit 2; }
commit="${1:?name the full 40-character main commit}"
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "name the full 40-character commit" >&2; exit 2; }
image="$account.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/edgartools-prod-images:loader-sha-${commit}"
aws ecr describe-images --repository-name edgartools-prod-images --image-ids "imageTag=loader-sha-${commit}" >/dev/null 2>&1 || {
  echo "the loader image for ${commit:0:8} is not in ECR: infra/load-pipeline/image-status.sh says where it stands" >&2; exit 2; }
machine="arn:aws:states:$AWS_DEFAULT_REGION:$account:stateMachine:edgartools-prod-load-run"
old="$(aws stepfunctions describe-state-machine --state-machine-arn "$machine" --query definition --output text | python3 -c '
import re,sys; print(sorted(set(re.findall(r"arn:aws:ecs:[^\"]+:task-definition/[^\":]+:[0-9]+", sys.stdin.read())))[0])')"
family="${old##*/}"; family="${family%%:*}"
spec="$(mktemp)"; trap 'rm -f "$spec"' EXIT
aws ecs describe-task-definition --task-definition "$old" --query taskDefinition | python3 -c '
import json,sys
t=json.load(sys.stdin); image=sys.argv[1]
for c in t["containerDefinitions"]: c["image"]=image
keep=("family","pidMode","taskRoleArn","executionRoleArn","networkMode","containerDefinitions","volumes","placementConstraints","requiresCompatibilities","cpu","memory","runtimePlatform","ephemeralStorage")
json.dump({k:t[k] for k in keep if k in t},sys.stdout)' "$image" > "$spec"
new="$(aws ecs register-task-definition --cli-input-json "file://$spec" --query taskDefinition.taskDefinitionArn --output text)"
aws stepfunctions describe-state-machine --state-machine-arn "$machine" --query definition --output text | sed "s|$old|$new|g" > "$spec"
aws stepfunctions update-state-machine --state-machine-arn "$machine" --definition "file://$spec" >/dev/null
echo "the load runs commit ${commit:0:8}: ${old##*/} -> ${new##*/}"
