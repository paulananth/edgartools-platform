# Nothing is pinned to one PostgreSQL version

Status: open
Priority: P3
Type: task

Operator, 2026-12-07: "Never pin anything to pg16 no version-specific implementation remove it from Claude.md". `CLAUDE.md` no longer names a
version and states the rule ("No version-specific implementation"). What remains is measured below (counts of files that name PostgreSQL 16,
outside `.scratch/`): 86 files.

## Where the version is named

- **Code and CI that choose a version:** `infra/scripts/local-test-stores.py` (`IMAGE = "postgres:16-alpine"`), `scripts/ops/qualify_local_mastering.py` (the same image), `scripts/ci/pull-postgres-16.sh` (pulls and re-tags `postgres:16-alpine`; the file name carries the version), `.github/workflows/ci.yml` (a comment), `tests/support/pg16.py` and its users (`tests/integration/conftest.py` and others; the module and the `PG16_SERVER` and `PG16_ADMIN_URL` variables carry the version).
- **Docs and skills that say "PostgreSQL 16":** `docs/local-agent-testing.md`, `docs/agents/mastering-operations.md`, and the `bookkeeping`, `change-journal`, `aws-snowflake-operations` and `data-platform` skills.
- **Test docstrings** ("Real PG16") in the integration tests.

## Parts

- [ ] Read reality: which of these name a version only in words, and which make code behave differently on another version (an image tag, a statement that needs a newer server, an extension). Run the integration suite against one older and one newer supported server to find the second kind (a CI matrix leg, not a local full run).
- [ ] The image is one setting, not a literal: `infra/scripts/local-test-stores.py` and `scripts/ops/qualify_local_mastering.py` read it from one place (an environment variable with the platform's current default), and the CI pull script and fixtures take the same setting; rename `pull-postgres-16.sh`, `tests/support/pg16.py` and `PG16_*` to version-free names with every caller, in one change, test first (a test that the setting is read and that no version literal remains in the code paths).
- [ ] A statement or test that works only on one version is fixed or removed, each with the test that failed on the other version.
- [ ] Docs, skills and test docstrings say PostgreSQL, not a version (a lint over `skills/` and `docs/`, like the no-ticket-citation test, so it stays true).
- [ ] Learning → skill: `skills/testing/SKILL.md` (how a test names its database), or none.
