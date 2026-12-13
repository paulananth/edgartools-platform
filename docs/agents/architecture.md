# High-value files

Moved out of AGENTS.md (ticket 63) unchanged: the files an agent reads to find its way.

## High-Value Files

| Need | Location |
| --- | --- |
| CLI entry point | `bezalel/cli.py` |
| Source engine (reading and combining files; Rust behind a Python facade) | `crates/source-contract/`, `bezalel/rules/source_engine.py` |
| Rules: source extracts, Dataset Contracts, quality, merge rules, identifier types | `rules/`, read by `bezalel/rules/files.py` |
| Workers and Bookkeeping | `bezalel/workers/`, `bezalel/bookkeeping/` |
| MDM store and the Merge Stage | `bezalel/mdm/`, migrations in `bezalel/mdm/migrations/` |
| RDM | `bezalel/rdm/` |
| Silver writer | `bezalel/silver_writer/` |
| Agent context command | `bezalel/context.py` |
| Journal evidence and recovery | `bezalel/application/` |
| AWS account Terraform | `infra/terraform/accounts/{dev,prod}/` |
| AWS access Terraform | `infra/terraform/access/aws/accounts/{dev,prod}/` |
| AWS Terraform modules | `infra/terraform/modules/` |
| Hosted MDM store (Snowflake Postgres) | `infra/snowflake/postgres/` |
| The one Docker image | `Dockerfile`, built by `.github/workflows/loader-image.yml` |
| Shared local PostgreSQL | `docs/local-agent-testing.md`, `infra/scripts/local-test-stores.py` |

Large files should be read in chunks before editing: `bezalel/mastering/merge.py`, `skills/data-platform/READING.md` and `skills/data-onboarding/SKILL.md`.
