# Snowflake access controls as code

`accounts/prod` holds the read-only roles and key-pair service users the access audit relies on (`EDGARTOOLS_PROD_LOG_READER`,
`EDGARTOOLS_PROD_AUDITOR`), and the shared Gold analysis reader (`EDGARTOOLS_GOLD_ANALYSIS_READER`), alongside the Gold writer,
monthly credit monitor and account statement timeout. It is applied by the access-admin service identity, never by a person's administrator account.

```bash
python skills/access-audit/scripts/access_remediate.py bootstrap     # once: the access-admin identity and its key pair
python skills/access-audit/scripts/access_remediate.py plan          # what would change; refuses a destroy
python skills/access-audit/scripts/access_remediate.py apply --words "<the operator's words>"
python skills/access-audit/scripts/access_audit.py                   # the re-audit
```

Objects made by hand before this root existed are imported once (`terraform import`), so a plan shows no change for them:
the two roles and users, the database owner role with its grant and the Gold database's ownership, the operations database's ownership, the monitor and the grants. No credential policy is kept: every platform login is a
`TYPE = SERVICE` user, which Snowflake never lets sign in with a password.
Warehouses are not managed here: attaching the monitor to a warehouse stays an `ALTER WAREHOUSE` until the warehouses are
imported as resources.

## Provision and prove the Snowflake deployer

Run from the repository root:

```bash
uv run python skills/access-audit/scripts/access_remediate.py deployer-config
uv run python skills/access-audit/scripts/access_remediate.py plan
```

The first command puts the deployer settings and key pair in `~/.config/edgartools/deployer/`.
Use `--warehouse` when Terraform uses a warehouse other than `COMPUTE_WH`. The access administrator
reviews and applies the Terraform plan through the access remediation command.

Use a named rehearsal target to exercise DDL, mirror create and table changes, suspension and
resumption, and `dbt build` through the deployer. Verify the target and resulting objects, that the
deployer cannot grant itself roles, and that the loader still refreshes the mirror with its own
login. After Gold succeeds through the deployer, set `TF_VAR_retire_gold_writer_login=true` in the
persistent access configuration and apply that reviewed change to disable the separate Gold login.
Keep the Gold role so existing views retain their owner. The access administrator can re-enable
the prior login during rollback.

## Run Snowflake deployments

From an agent worktree, run the requested operation:

```bash
uv run --extra mirror python skills/data-platform/scripts/snowflake_deploy.py ddl --sql-file <reviewed-statement.sql>
uv run --extra mirror python skills/data-platform/scripts/snowflake_deploy.py gold
```

DDL uses the platform owner role. Gold generates the dbt project and builds views under the Gold role.

The hosted initialization runbook runs only on an explicit operator request. Use the existing
PostgreSQL store owner for schema steps and the deployer for the Snowflake steps.
