# Development and deploy commands

Part of the `aws-snowflake-operations` skill: [SKILL.md](SKILL.md) says when to read this.

## Development Commands

> **Tooling:** always use `uv` for Python dependency management and Python CLI
> execution in this repo. The lockfile is `uv.lock`; never invoke bare `pip`.
> Use `uv sync` for project deps, `uv pip install` for deliberate one-off
> installs, and `uv run --with <package>` for a transient tool.
>
> **Docker runtime:** use the Docker context already configured on the machine.
> Leave `DOCKER_HOST` unset. The one image is built by the Loader image workflow from `main`
> (`.github/workflows/loader-image.yml`); see "Image management" in [SKILL.md](SKILL.md).
> Local PostgreSQL 16 for agents is the shared server in
> "Initialize shared local PostgreSQL" (`docs/local-agent-testing.md` in the repository).

```bash
# SEC User-Agent for a provider capture (provider_capture); must contain an email
export EDGAR_IDENTITY="EdgarTools Platform <email>"
export AWS_DEFAULT_REGION=us-east-1  # infra is us-east-1, not the default us-east-2

# Install project deps (uses uv.lock)
uv sync --extra s3 --extra mdm-runtime

# CLI: start with doctor (the data-platform skill, Setup)
edgar-warehouse --help
edgar-warehouse doctor

# Terraform — AWS infra
cd infra/terraform/accounts/prod
terraform plan
terraform apply
```
