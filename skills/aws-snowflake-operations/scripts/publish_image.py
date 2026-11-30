#!/usr/bin/env python3
"""Copy the CI-built loader image of a main commit from GHCR to ECR, from this machine (Mac or Windows).

    uv run --with tzdata python publish_image.py [<full 40-character commit>]      default: main's newest commit

The break-glass path of the build's own publish step (`.github/workflows/loader-image.yml`): it builds nothing, so the
image stays the one CI built. It refuses a commit that is not on main with a green CI, and one CI has not built; it reads
the tag back from ECR before it says published; and it records who ran it and when. Needs docker, the AWS CLI, git and gh.
"""
from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = "paulananth/edgartools-platform"
GHCR = f"ghcr.io/{REPO}"
ACCOUNT, REGION, REPOSITORY = "690839588395", "us-east-1", "edgartools-prod-images"
LOG = Path.home() / ".local" / "share" / "edgartools" / "image-publish.log"


def run(*command: str, stdin: str | None = None, check: bool = True) -> str:
    done = subprocess.run(command, input=stdin, capture_output=True, text=True, check=False)
    if check and done.returncode:
        sys.exit(f"{command[0]} {command[1]} failed: {(done.stderr or done.stdout).strip().splitlines()[-1:]}")
    return done.stdout.strip() if done.returncode == 0 else ""


def stamp() -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M ET")
    except Exception:  # noqa: BLE001  Windows without tzdata: say UTC rather than a wrong zone
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def main(argv: list[str]) -> int:
    commit = argv[0] if argv else run("git", "ls-remote", f"https://github.com/{REPO}.git", "refs/heads/main").split()[0]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        sys.exit("name the full 40-character commit, not a short one")
    tag = f"loader-sha-{commit}"
    if run("aws", "sts", "get-caller-identity", "--query", "Account", "--output", "text") != ACCOUNT:
        sys.exit("not the platform's AWS account")
    registry = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com"
    in_ecr = ["aws", "ecr", "describe-images", "--region", REGION, "--repository-name", REPOSITORY, "--image-ids", f"imageTag={tag}"]
    if subprocess.run(in_ecr, capture_output=True).returncode == 0:
        print(f"already published: {commit[:8]} is in ECR")
        return 0
    if run("gh", "api", f"repos/{REPO}/compare/main...{commit}", "--jq", ".status") not in ("identical", "behind"):
        sys.exit(f"{commit[:8]} is not on main")
    green = run("gh", "run", "list", "--repo", REPO, "--workflow", "CI", "--commit", commit, "--status", "success", "--json", "databaseId", "--jq", "length")
    if green in ("", "0"):
        sys.exit(f"CI has not passed on {commit[:8]}")
    source, target = f"{GHCR}:{tag}", f"{registry}/{REPOSITORY}:{tag}"
    if subprocess.run(["docker", "manifest", "inspect", source], capture_output=True).returncode:
        sys.exit(f"CI has not built {commit[:8]}: the Loader image workflow has not finished on it")
    who = run("aws", "sts", "get-caller-identity", "--query", "Arn", "--output", "text")
    run("docker", "pull", "-q", "--platform", "linux/arm64", source)
    run("docker", "login", "--username", "AWS", "--password-stdin", registry,
        stdin=run("aws", "ecr", "get-login-password", "--region", REGION))
    try:
        run("docker", "tag", source, target)
        run("docker", "push", "-q", target)
    finally:
        run("docker", "logout", registry, check=False)
    if subprocess.run(in_ecr, capture_output=True).returncode:
        sys.exit(f"{commit[:8]} is not in ECR after the push")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    when = stamp()
    with LOG.open("a") as handle:
        handle.write(f"{when}  {who}  published {commit}\n")
    print(f"published: {commit[:8]} is in ECR (by {who} at {when})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
