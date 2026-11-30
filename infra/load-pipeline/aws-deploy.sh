#!/usr/bin/env bash
# Deploy the hosted load machine: infra/terraform/load-machine, on the loader image the build published to ECR for a main
# commit (default: main's newest). Run once after an image is published or the machine changes, never as part of a load.
# It reads that image and never builds, copies or pushes one (the build owns publishing: .github/workflows/loader-image.yml).
#
#   infra/load-pipeline/aws-deploy.sh [<main commit, 40 characters>]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
terraform_root="$here/../terraform/load-machine"

export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
account=690839588395
[ "$(aws sts get-caller-identity --query Account --output text)" = "$account" ] || { echo "not the platform's AWS account" >&2; exit 2; }

commit="${1:-$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)}"
image="$account.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/edgartools-prod-images:loader-sha-${commit}"
aws ecr describe-images --repository-name edgartools-prod-images --image-ids "imageTag=loader-sha-${commit}" >/dev/null 2>&1 || {
  echo "the loader image for commit ${commit:0:8} is not in ECR: the build publishes it (the Loader image workflow); infra/load-pipeline/image-status.sh says where it stands" >&2; exit 2; }

[ -f "$terraform_root/backend.hcl" ] || cp "$terraform_root/backend.hcl.example" "$terraform_root/backend.hcl"
tf() { terraform -chdir="$terraform_root" "$@"; }
tf init -input=false -backend-config=backend.hcl >/dev/null
tf apply -input=false -auto-approve -var "image=$image" >/dev/null
machine="$(tf output -raw run_state_machine_arn)"
echo "deployed: the load runs commit ${commit:0:8}"
echo "start a load from anywhere (the name is the run's label):"
echo "  aws stepfunctions start-execution --region $AWS_DEFAULT_REGION --state-machine-arn $machine --name aws-<date ET>"
