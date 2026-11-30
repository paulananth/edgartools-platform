#!/usr/bin/env bash
# Read-only: is the loader image of a commit built (GHCR, by CI) and copied (ECR, by aws-load.sh)? Exits 0 when it is built, which
# is all a load needs: aws-load.sh copies it to ECR itself. Nothing is built or pushed here.
#
#   infra/load-pipeline/image-status.sh [<full 40-character commit>]     default: main's newest commit
set -euo pipefail
commit="${1:-$(git ls-remote https://github.com/paulananth/edgartools-platform.git refs/heads/main | cut -f1)}"
# The tag holds the whole commit: a shortened one names a different, absent tag.
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "name the full 40-character commit, not a short one" >&2; exit 2; }
tag="loader-sha-${commit}"

if docker manifest inspect "ghcr.io/paulananth/edgartools-platform:${tag}" >/dev/null 2>&1; then
  built=true; echo "GHCR: built (${commit:0:8})"
else
  built=false; echo "GHCR: not built (${commit:0:8}): CI or the Loader image workflow has not finished on it"
fi
if aws ecr describe-images --region us-east-1 --repository-name edgartools-prod-images --image-ids "imageTag=${tag}" >/dev/null 2>&1; then
  echo "ECR: copied (${commit:0:8})"
else
  echo "ECR: not copied (${commit:0:8}): aws-load.sh copies it once, when a load starts"
fi
[ "$built" = true ]
