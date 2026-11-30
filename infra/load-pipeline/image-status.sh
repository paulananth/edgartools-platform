#!/usr/bin/env bash
# Read-only: has the build published the loader image of a commit to GHCR (the local load reads it) and to ECR (the AWS load reads
# it)? Exits 0 when both have it. Nothing is built, copied or pushed here: the build owns publishing (loader-image.yml).
#
#   infra/load-pipeline/image-status.sh [<full 40-character commit>]     default: main's newest commit
set -euo pipefail
commit="${1:-$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)}"
# The tag holds the whole commit: a shortened one names a different, absent tag.
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "name the full 40-character commit, not a short one" >&2; exit 2; }
tag="loader-sha-${commit}"

if docker manifest inspect "ghcr.io/paulananth/edgartools-platform:${tag}" >/dev/null 2>&1; then
  ghcr=true; echo "GHCR: published (${commit:0:8})"
else
  ghcr=false; echo "GHCR: not published (${commit:0:8}): the Loader image workflow has not finished on it"
fi
if aws ecr describe-images --region us-east-1 --repository-name edgartools-prod-images --image-ids "imageTag=${tag}" >/dev/null 2>&1; then
  ecr=true; echo "ECR: published (${commit:0:8})"
else
  ecr=false; echo "ECR: not published (${commit:0:8}): the build's AWS sign-in is skipped when ECR_PUSH_ROLE_ARN is unset, so a green workflow can leave it absent; apply the prod access role and set the variable, or run publish_image.py (skills/aws-snowflake-operations)"
fi
[ "$ghcr" = true ] && [ "$ecr" = true ]
