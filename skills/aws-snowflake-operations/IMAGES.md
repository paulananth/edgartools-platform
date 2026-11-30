# Image management

Part of the `aws-snowflake-operations` skill: [SKILL.md](SKILL.md) says when to read this.

## The one image

The platform has one container image, built from `Dockerfile`: the loader. It holds the locked dependencies, the compiled source
engine and the repository's `edgar_warehouse`, `rules`, `sources`, `destination` and `skills`, and `/app/COMMIT`, the commit it
was built from (readiness and the gate read it in place of git). Its entrypoint is the load worker (the activity worker of the data-operations skill); any other command runs by overriding the
entrypoint. Nothing else in the repository builds an image.

| What | Where |
|---|---|
| Build | `.github/workflows/loader-image.yml`, only from a `main` commit that passed CI; a pull request that changes `Dockerfile` builds without pushing |
| Tag | `ghcr.io/paulananth/edgartools-platform:loader-sha-<commit>` (immutable, one per commit) |
| Smoke | The workflow runs the built image: commit file, CLI, driver imports, `readiness.py --list`, `load_jobs.py --list` |
| AWS copy | `infra/load-pipeline/aws-load.sh` copies the tag of `main`'s newest commit to ECR (`edgartools-prod-images`) once and reads the tag back before it goes on; the load machine runs that tag |
| Local | `infra/load-pipeline/load.sh` pulls the same tag |

Use AWS ECR only for deployable images. Do not add non-AWS registry targets, SDKs, ODBC drivers or deployment steps to the image
unless the platform architecture changes explicitly.

## Is the image there

Ask the script, never a hand-typed tag: `bash infra/load-pipeline/image-status.sh` reads main's newest commit and says whether CI built the image (GHCR) and
whether `aws-load.sh` has copied it to ECR. The tag holds the full 40-character commit; a shortened one names a tag that does not exist, and "not found" for it
means nothing. GHCR built is all a load needs. ECR holds only the commits `aws-load.sh` has copied, so it is normally behind main until a load starts:
that is not a gap, and nobody builds or pushes an image by hand. The images in the local Docker daemon are pulls of CI's builds, never local builds.

## Building and checking it

A change to `Dockerfile`, `uv.lock`, `crates/` or any copied folder reaches a load only through the workflow: merge to `main`,
wait for CI and the Loader image workflow, then start the load (both load scripts refuse until the tag of `main`'s newest commit
exists). To test a `Dockerfile` change before merging, open the pull request: the workflow builds and smokes it.

A local build, with the configured Docker context (`docker info` answers; leave `DOCKER_HOST` unset):

```bash
docker build --build-arg COMMIT=$(git rev-parse HEAD) -t edgartools-loader:local .
```

After a build, check `docker system df` and clear unused build cache with `docker builder prune`; keep named volumes.

## ECR

`edgartools-prod-images` holds the `loader-sha-<commit>` tags `aws-load.sh` copies, and the repository keeps mutable-tag
settings from Terraform (`infra/terraform/modules/warehouse_runtime`). Prune with `infra/scripts/cleanup-ecr-images.sh` (a dry run
unless `--apply`): it keeps every tagged image (so the tag the next load copies is never removed) and every digest an ECS task runs, and deletes
untagged, inactive images. `--apply` refuses while a load task or execution runs, and records who ran it and when (their ARN, ET time) in `~/.local/share/edgartools/ecr-cleanup.log`.
