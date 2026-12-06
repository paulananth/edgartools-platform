# Keep Snowflake deployer access under independent administration

Agents use one Snowflake service user for platform DDL, database initialization, managed mirror lifecycle operations, and Gold builds. GitHub Actions validates repository changes. The Snowflake Access Administrator creates the deployer, controls its role grants, and can rotate or revoke its credentials independently. This gives platform releases a single identity and preserves independent recovery if its credentials are compromised.

Stopping a mirror suspends replication so the target database remains available and replication can resume. Retirement is a separate operation with an explicit choice about target database retention.

The deployer changes the set of mirrored tables. The loader refreshes the existing set after a successful load using its runtime credentials.

Hosted initialization runs only when the operator explicitly requests it. The agent uses the existing store-owner credentials for PostgreSQL schema changes and the deployer identity for the Snowflake steps. Pull requests, merges and scheduled loads never trigger initialization.

## Implementation and verification

- Provision the deployer as a key-pair service user in the Snowflake access Terraform root. Use `~/.config/edgartools/deployer/deployer.env` for local connection settings and the path to the private key. Keep live settings and private keys outside Git.
- Grant the deployer the platform DDL, mirror lifecycle and Gold roles it needs. Keep the roles that own the existing mirror and Gold objects so the new user can manage them without replacing their ownership. Validate Gold through the deployer before retiring the separate Gold login.
- Route agent-run initialization and deployments through the existing store setup, mirror and dbt entry points. Require an explicit operation and verify the target account before applying. Report the deployed commit and the operation's readback. GitHub Actions runs validation without a production deployer credential.
- For rollout, review the access Terraform plan and prove that the deployer can run DDL and build Gold without changing its own grants. Verify mirror creation, table membership changes, suspension and resumption on an authorized rehearsal target. Confirm that a successful load still refreshes the mirror with loader credentials. Treat retirement as a separate operation with an explicit target retention choice.
