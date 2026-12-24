---
name: aws-snowflake-operations
description: This platform's AWS and Snowflake operations - the one live AWS account, the hosted MDM store on Snowflake Postgres, Snowflake credit usage, Terraform, ECR images and deploy recipes. Use before running any AWS, Snowflake, Terraform, image build or deploy command.
---

# AWS and Snowflake Operations

Read before any AWS, Snowflake, Terraform, image or deploy command.

## AWS account map (READ THIS before running any AWS command)

**The platform lives in AWS account `690839588395` (current/active).** All `edgartools-*`
resources, ECR images, ECS clusters, and Terraform state should target `690839588395`.

**Account `077127448006` is decommissioned.** Do not provision resources there. Its Terraform state backups are at
`~/edgartools-077-tfstate-backups-FINAL` and `infra/.aws-tfstate-backups/`. Configuration references to it are stale;
target `690839588395`. Final account closure requires the account root or AWS Organizations management account.

## One environment

There is one environment, prod: AWS account `690839588395` and the `edgartools-prod` Snowflake connection.
No dev environment exists on AWS or on Snowflake; a command that targets dev has nothing to reach.

**Names.** The product and its code are Bezalel; the private configuration folder is `~/.config/bezalel`. The live resources
(AWS, Snowflake, the mirror `edgartools_mirror`, the catalog service `edgartools-rules`, the acquisition roles) keep their
`edgartools-*` names: they are this deployment's identities. A rename is a rebuild of that resource, done only when it is rebuilt
anyway and on the operator's words.

## What is running in AWS

For active compute, load jobs, schedules and idle resources that still incur
charges, follow [RUNNING.md](RUNNING.md). Query live state on each request;
an idle cluster or a low Cost Explorer total does not establish that the account
has no running work.

## Checking AWS costs

For daily or month-to-date charges and a service breakdown, follow
[COSTS.md](COSTS.md). Use live Cost Explorer results, state the billing window
and observation time in ET, and identify estimated charges and tax.

## Data layers

| Layer | Location | Description |
|-------|----------|-------------|
| **Bronze** | S3 (`s3://<bucket>/`) and local captures | Provider files as captured, one receipt per file. Never mutated. |
| **Merge Stage and MDM** | PostgreSQL (local, or Snowflake Postgres when hosted) | Pre-merge records wait in the Merge Stage; the golden record is in MDM. |
| **RDM** | PostgreSQL | Code sets and their versions. |
| **Silver** | PostgreSQL, written by `bezalel/silver_writer/` | Every detail of each source, typed and keyed. |
| **Mirror** | Snowflake mirror database (named in `rules/snowflake.yaml`) | One managed Postgres mirror database with Snowflake-managed Iceberg tables for approved final MDM, RDM and Silver outputs. Consumers read it; the mirror owns writes. |
| **Gold** | Snowflake writable destination (database and schema named in `rules/snowflake.yaml`) | Use dbt when consumption requirements need transformations of approved mirror inputs. Direct mirror reads do not need dbt. Gold writes outside the managed mirror database. |

Gold reads the managed Iceberg mirror of the PostgreSQL data database. The
`MIRRORED` readiness gate requires exact readback against `sources/managed-mirror.yaml`.
For a reset, keep the existing mirror and databases; follow the
[hosted reset](../data-operations/HOSTED-RESET.md).
Inventory live rehearsal targets first. If only production is available,
obtain explicit approval for isolated test resources before provisioning;
production never substitutes for a rehearsal.

## Retiring a Snowflake database

For an architecture change that removes a Snowflake database, resolve the exact
database name first; a database is not a schema. Use the production connection
and an administrative role to inventory it before deletion:

```sql
SHOW DATABASES LIKE '<database_name>';
SHOW SCHEMAS IN DATABASE <database_name>;
SHOW OBJECTS IN DATABASE <database_name>;
SHOW GRANTS ON DATABASE <database_name>;
```

Inspect grants and all objects in each user schema as well. `SHOW OBJECTS IN
DATABASE` includes built-in `INFORMATION_SCHEMA` views; separate those from
user-owned objects when assessing impact. Check dependencies and retention,
and record both with the proposed drop.

Check managed mirror ownership before a database drop. For a mirror target,
follow the Snowflake Postgres mirror skill's `DROP_MIRROR` workflow and its
approval checkpoint; do not drop the target database directly. If mirror
inventory is denied because the `snowflake` application lacks `USAGE` on the
source Postgres instance, use `SHOW TASKS IN ACCOUNT` to check for
`APPLY_MIRROR_<mirror_name>` tasks. An empty task list does not establish
historical mirror ownership. If target ownership remains uncertain, stop before
dropping the database and report the missing evidence. Do not add the
application grant just to complete preflight without authorization, because it
changes access and may affect active mirrors.

Check for network-rule policy associations before dropping the database. A
network rule inside the database can be referenced by a network policy attached
to a live Postgres instance, which blocks `DROP DATABASE ... CASCADE`. Use
`SHOW NETWORK RULES IN SCHEMA <database>.<schema>`, `SHOW NETWORK POLICIES`,
`DESC NETWORK POLICY <policy_name>`, and `DESCRIBE POSTGRES INSTANCE
<instance_name>`; inspect only rule names and policy associations. Never print
IP lists or `access_roles`. If a contained rule is referenced by an active
policy, stop: relocating the rule while preserving access or removing the
association is a separate network-security change. Obtain authorization for
that exact change and verify the new policy reference before retrying the
database drop.

After the owner explicitly authorizes deletion of the named database and its
inventoried contents, run `DROP DATABASE <database_name> CASCADE` and verify it
is absent with `SHOW DATABASES LIKE '<database_name>'`. Do not remove other
account objects, database grants, Postgres instances, network policies, or
integrations as part of this operation unless they are separately requested
and inventoried.

For the selected single managed Iceberg mirror architecture, consult
[`SINGLE-DATABASE-ICEBERG.md`](../data-platform/SINGLE-DATABASE-ICEBERG.md).
The writable Gold destination requires approval of its exact database and
schema names; an existing operational object does not establish that approval.
Retiring an existing database does not complete source consolidation or the hosted mirror
qualification described there.

## Checking Snowflake credit usage

For total account consumption over a rolling 48-hour window, query
`SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY` and group by `SERVICE_TYPE`. This
view includes non-warehouse services as well as warehouse cloud-services
usage; use `WAREHOUSE_METERING_HISTORY` only when the question is specifically
warehouse attribution.

Select the connection through
[Data Platform connection setup](../data-platform/SKILL.md#connection-urls-and-environment).

```sql
SELECT
    CONVERT_TIMEZONE('America/New_York', CURRENT_TIMESTAMP()) AS AS_OF_ET,
    CONVERT_TIMEZONE(
        'America/New_York', DATEADD(HOUR, -48, CURRENT_TIMESTAMP())
    ) AS WINDOW_START_ET,
    SERVICE_TYPE,
    ROUND(SUM(CREDITS_USED), 6) AS TOTAL_CREDITS,
    ROUND(SUM(CREDITS_USED_COMPUTE), 6) AS COMPUTE_CREDITS,
    ROUND(SUM(CREDITS_USED_CLOUD_SERVICES), 6) AS CLOUD_SERVICES_CREDITS,
    CONVERT_TIMEZONE('America/New_York', MIN(START_TIME)) AS FIRST_METERED_START_ET,
    CONVERT_TIMEZONE('America/New_York', MAX(START_TIME)) AS LAST_METERED_START_ET
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY
WHERE START_TIME >= DATEADD(HOUR, -48, CURRENT_TIMESTAMP())
  AND START_TIME < CURRENT_TIMESTAMP()
GROUP BY SERVICE_TYPE
ORDER BY TOTAL_CREDITS DESC;
```

Sum `TOTAL_CREDITS` across service rows for the account total. Report the
observation time and rolling-window start in `America/New_York`; account-usage
data can lag, and the newest hourly interval may be incomplete. Treat recent
usage as provisional and recheck after it catches up before billing
reconciliation. If a selected column fails compilation, inspect the live view
with `DESC VIEW SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY` rather than assuming
an adjustment column exists. Avoid ordering by `SUM(CREDITS_USED)` when the
selected alias is also named `CREDITS_USED`; Snowflake can resolve the alias
inside the aggregate and report a nested-aggregate error. Use an unambiguous
alias and order by that alias. Ordinal ordering (`ORDER BY 2 DESC`) only works
while the credit column is the second selected column: adding a column in
front of it silently orders by the wrong one, so order by the alias instead.

## The hosted MDM store

- **A login holds `CONNECT`, never `TEMPORARY`.** Run-time code creates no table, temporary ones included: the silver
  writer applies each batch straight into its table and the financials builds run as one statement
  (`tests/architecture/test_no_temporary_tables_at_run_time.py` refuses one). `provision_hosted_store.py` revokes PUBLIC
  from each database and grants its logins `CONNECT` only. A live store provisioned earlier keeps `TEMPORARY` until the
  next provisioning or reset.
- **One instance holds every store**, not MDM alone: [connection duties](../data-platform/CONNECTIONS.md#database-connections-and-duties)
  says which database holds which. Before any drop, list its databases and name every
  store it holds to the operator: `DROP POSTGRES INSTANCE` deletes them all, with no undrop and no backup unless one
  was taken first.
- **The instance's own extension schemas** (`lake_iceberg`, `lake_table`, `__pg_lake_table_writes`, `snowflake_cdc`, and
  `pg_stat_statements` in `public`) belong to its platform role and are readable by every login. The owner login cannot revoke on
  them (`REVOKE` only warns); a reader's read-back names them apart from the stores' schemas.
- **A fresh instance** is created with the snowflake-postgres skill's `pg_connect.py --create` (it saves the
  administrator's login privately, never shown). Its hostname can take several minutes to resolve after `READY`, and a
  machine that looked it up too early keeps "not found" cached: compare with a public resolver before waiting longer
  (data-operations runbook, "Initialize a hosted store", step 1). Then give it its logins and databases with the data-platform skill's
  `scripts/provision_hosted_store.py`, and follow the data-operations runbook, "Initialize a hosted store".
- **Reachability through a network policy** is decided by the policy's network rules of mode `POSTGRES_INGRESS`;
  `ALLOWED_IP_LIST` does not apply to an instance. A checker that reads only the IP list reports every rule-based
  policy as denied: resolve the rules before concluding an address is blocked, and change no policy on that report.
- Its connection files live in `~/.config/bezalel/hosted/` (`owner.env` the owner login, `worker.env`,
  `governance.env`; folder and files owner-only), beside the other private env files, never in a repo `.env` (each
  worktree is a checkout of a public repository) nor among the disposable local stores, whose folders are deleted when
  unused. This is the one folder: `load --stores` takes it, and a second copy elsewhere goes stale. Source `worker.env`
  before a hosted load; never print its values. Its manifests are the run artifacts (large); the manifest root in
  `worker.env` names where they go.
- `mdm init` does not run automatically on deploy. Treat any prod deploy carrying new migration files
  as incomplete until it has been re-run explicitly — "the image is current" and "the migration was
  applied" are separate facts.
- Snowflake-hosted Postgres re-grants `snowflake_write`'s baseline DML as a platform side effect of
  `ALTER POSTGRES INSTANCE ... RESET ACCESS FOR '<role>'` for *either* role, so run `mdm init` as the last
  database-mutating step after any reset. A reset also replaces that role's password, so it needs the operator's word.


## Pipeline and runtime rules

- Bounded work and idempotent output are the `bookkeeping` skill's (DESIGN: a bounded, validated
  child-work manifest; immutable output by conditional creation, `IfNoneMatch: *`), the one source for them.
- Any "same calendar day" check needs an explicit timezone, and the right one is the business
  process's — `America/New_York` via `pytz` (`zoneinfo` needs a tz database these images don't install).
- A one-time backfill CLI's `--dry-run` needs a `--limit` from the start: proving the logic on real data
  needs tens of rows; only estimating full-run cost needs the whole table.
- Before running a multi-step workflow step by step by hand, look for the one already built (a
  Bookkeeping run, a committed script).
- **The account holds one state machine for loads:**
  `infra/load-pipeline/state-machine.asl.json`, run by the data-operations skill's pipeline. Before a state
  machine is deleted, its definition and tags are saved outside the repository (`describe-state-machine`,
  `list-tags-for-resource`), and the check is that nothing runs it: no running execution, no schedule, no
  event-rule target. The two event rules Step Functions keeps for its own `.sync` tasks are its own; leave them.
- Provisioning that isn't Terraform or a committed script does not survive an account rebuild, however
  carefully a runbook describes it. And when one stage turns out to have been an uncommitted manual step,
  assume every later stage in the same family is too.
- A check that can silently run against stale, superseded infrastructure makes a false positive and a
  false negative look identical to success. Confirm the *code* under test is what is actually running
  before treating a clean result as evidence — a SQL contract "applied successfully" says nothing about
  the image that writes to it.

## Access identities (read-only first)

- Every tool, monitor and audit uses a named, least-privilege identity. The person's own administrator account (password,
  `ACCOUNTADMIN`) is never used by an agent, never changed and never planned against; it must stay as it is.
- A read-only identity is a key-pair service user (type `SERVICE`, no password; connection `authenticator = "SNOWFLAKE_JWT"`)
  on a role that holds only what it reads. Reading the Postgres server log: Snowflake's `EVENTS_VIEWER` application role gives
  `SELECT` on `SNOWFLAKE.TELEMETRY.EVENTS_VIEW`, not on the events table; the instance's id is the first label of its host name
  and filters `resource_attributes['instance.id']`. Auditing: the security, usage and governance viewer database roles plus
  `MONITOR USAGE ON ACCOUNT`.
- `ACCOUNT_USAGE` lags by minutes to hours (a new user or grant is missing at first), and a view the role may not read fails:
  treat both as "not tested", never as "empty, so clean".
- These identities, the resource monitor, the statement timeout and the key-pair-only authentication policy are code
  (`infra/terraform/access/snowflake`), applied by a dedicated access-admin service identity ([Fixing an access
  finding](#fixing-an-access-finding)), not by hand. The [access-audit](../access-audit/SKILL.md) skill grades them.
- Analytical skills share the Gold reader service identity `EDGARTOOLS_GOLD_ANALYSIS_READER`. Its private connection settings live in
  `~/.config/bezalel/gold-analysis-reader/gold-analysis-reader.env`; its key pair stays in that owner-only folder. The role has
  `USAGE` on the warehouse and configured Gold database/schema and `SELECT` on current and future Gold tables/views; it has no persistent
  write grants or access to the mirror/other databases. Snowflake allowed a session-scoped temporary table in validation; closing the
  connection removes it. Data-science, data-storytelling and other analysis skills share this connection.
- The server log quotes the data a failed statement held: read it only through the monitoring script, which drops those lines.
- The Snowflake deployer is the key-pair service user for explicitly requested agent deployments. Its connection settings live in
  `~/.config/bezalel/deployer/deployer.env`. The access administrator provisions and revokes the deployer through the access root.
  The hosted PostgreSQL deployer is another login with its own file, `~/.config/bezalel/hosted/deployer.env`
  ([connection setup](../data-platform/CONNECTIONS.md)); `deploy-silver.sh` takes that one, never this file.
  GitHub Actions validates repository changes.
- The deployer uses the platform owner role for DDL and the Gold role to build views from the approved mirror.
  See the [Snowflake deployment runbook](https://github.com/paulananth/edgartools-platform/blob/main/infra/terraform/access/snowflake/README.md#run-snowflake-deployments).
  After each mirror creation run
  `mirror_sql.py grant-reader --role EDGARTOOLS_GOLD_WRITER | mirror_run.py`.
- Build Gold as the deployer: [snowflake_deploy.py](../data-platform/scripts/snowflake_deploy.py) `gold` (`uv run --extra mirror`). Say the
  view and test counts the render gives before the run, then read it back: dbt exits 0 only when every view built and every
  link test passed, and `readiness.py --gold` lists the views as the Gold reader (`PASS GOLD`). That gate proves view names only:
  after a mirrored table is renamed or rebuilt, build Gold again and read one row of every view. A failing link test makes dbt
  skip the views after it, which then keep their old text.
- For mirror lifecycle and membership changes, `mirror_run.py` connects as the deployer under the mirror operator role. That role holds
  `SNOWFLAKE.POSTGRES_MIRROR_ADMIN` and owns the Postgres instance for `CREATE_MIRROR`. The loader uses its mirror operator login
  from `~/.config/bezalel/mirror-operator/mirror-operator.env` for refresh and readiness.
- An access change made by an account owner's SQL, before the access-admin identity exists, is the same objects as the Terraform
  and is written there too; import them (`terraform import`) before the first apply, or the plan tries to create them again.

## Fixing an access finding

A finding from the [access-audit](../access-audit/SKILL.md) skill is fixed here, as code, with no hand steps
([access_remediate.py](../access-audit/scripts/access_remediate.py); the Terraform root is `infra/terraform/access/snowflake/accounts/prod`).
The auditor never fixes; this procedure never grades.

1. `bootstrap` creates a key pair for a dedicated **access-admin** service identity (a role that creates roles, users and
   policies and grants them; never `ACCOUNTADMIN`) and prints the one-time SQL that creates it, holding the public key only. An
   account owner runs that SQL once; nothing else is ever run by hand.
2. `plan` runs Terraform as that identity and summarises creates, updates and destroys. It refuses a plan that touches the
   operator's own administrator account, and any destroy unless `--allow-destroy`.
3. `apply --words "<the operator's exact words>"` records the words with the ET time and the plan counts
   (`.scratch/access-audit/approvals.jsonl`), then applies the saved plan.
4. Hand back to the access audit: re-run `access_audit.py` on the platform; the finding is closed only by the re-run's PASS.

**Each platform database holds one schema, and no credential policy object is kept**. Snowflake keeps a password or authentication policy only inside a schema, so none is made: every platform login is a `TYPE = SERVICE` user, which Snowflake never lets sign in with a password, and a person's password follows Snowflake's built-in rules. The hosted Postgres ingress network rule, which Snowflake also keeps only in a schema, lives in the operations database (`operations` in `rules/snowflake.yaml`, approved for that rule alone). [one_schema_sql.py](scripts/one_schema_sql.py) prints the SQL that moves an account to this layout, run by an administrator; the audit's POL and SCH controls check it. A new database needs the operator's approval first; use the platform's native feature before adding an object.

Objects made before the root existed are imported once, so a plan shows no change for them. A permission error from the
access-admin identity is reported as the missing privilege to grant it; it is never worked around with an administrator.
### A new, empty Snowflake account

The `edgartools-prod` connection names the account. A new account is empty: no warehouse, databases, users or Postgres
instance. Point every service connection's `account` at it, then, in order:

1. `access_remediate.py bootstrap` prints the access-admin SQL and the owner-only SQL; the owner runs the first block
   (warehouse, role, user, grants), nothing else by hand. `plan` and `apply` read the organization, account, key files and a
   per-account state key themselves.
2. Snowflake lets only the owner create a resource monitor and set an account parameter, and only a role that holds the database
   owner role can run a script in a platform database: run the owner block after the first `apply`, then `terraform import` the two
   guards. A `does not exist or not authorized` on a grant names an object not made yet (a database, the network policy, the Postgres
   instance): make it with the script that owns it, then apply again until `plan` shows no change.
3. A fresh account holds the Gold and operations databases (one schema each, from `rules/snowflake.yaml`), the ingress network
   rule and policy ([mdm_create_network_policy.sql](scripts/mdm_create_network_policy.sql)) and the Postgres instance; its stores,
   logins, AWS secrets and mirrors follow the data-operations runbook "Initialize a hosted store".
4. Test every service connection with `select current_account()`; "JWT token is invalid" means the user is not made yet.
5. The instance's compute family must be one the managed mirror supports (`STANDARD_*` or `HIGHMEM_*`; a burstable family
   blocks the mirror, and so every load). A resize is billable and needs the operator's word
   ([resize template](../data-platform/scripts/resize_instance.sql)); the mirror operator, who owns the instance, runs it.
   Create the Postgres instance with `pg_connect.py --create` run by `uv run --python 3.12` (the system Python lacks `tomllib`);
   send its output to a private file, since it holds the administrator's login. After a partly failed `apply`, run `plan` again:
   the saved plan is stale.
6. The private connection files and the loader's logins secret name an instance, not a connection: they keep naming the former
   account's store until the stores are initialized on the new instance and the secret is deployed from the new files. The
   readiness gate proves a store is ready, never which account holds it, and a service connection that reaches the new account
   proves nothing about the store. The gate's `ACCOUNT` check fails on a store that is not an instance of the account the
   mirror operator signs in to, so point the mirror operator's file at the new account first. Copy the former files aside before provisioning, so the former store stays readable.
7. Read back a load's counts before its account is dropped: dropping an account drops its hosted store, and a reload is a full run.

A finding about a person's own account (their MFA, their password) has no code fix: it is reported, and closes by the
operator's signed acceptance (owner, reason, expiry) or by moving the work to a service identity.

## Database ownership

Every database the platform creates is owned by the platform's one owner role (`owner` in `rules/snowflake.yaml`), never by ACCOUNTADMIN, which holds that
role and so keeps control. A database made by an administrator's
SQL has its ownership moved at once with `GRANT OWNERSHIP ON DATABASE <name> TO ROLE <owner> COPY CURRENT GRANTS` (never
`REVOKE CURRENT GRANTS`, above); `scripts/database_owner_sql.py` writes the statements from the names file and the databases named, and the
role and the grants belong in the access Terraform root. The exception is a managed
mirror's target database: while the mirror replicates (active or suspended) the Snowflake application owns the target
and `GRANT OWNERSHIP` is refused ("cannot be transferred while the mirror is active"); `CREATE_MIRROR` refuses a database that already exists, even one the
mirror operator owns, so the owner role cannot own a target in advance. `DROP_MIRROR(<mirror>, TRUE)` removes the target. A target left by
`DROP_MIRROR(<mirror>, FALSE)` is moved with the administrator's `GRANT OWNERSHIP ON DATABASE <name> TO ROLE <owner>` (no `COPY CURRENT GRANTS`: refused for
an application-owned object, and the mirror operator's own attempt gives "Insufficient privileges"), then dropped by that owner. A live target is administered through its database role `<DATABASE>_ADMIN`, which the mirror operator role holds (the owner role does not).

## Credentials on the command line

- Send `snow sql ... RESET ACCESS` and `aws secretsmanager get-secret-value` output directly to the credential-consuming script. Keep diagnostics inside that script and print only non-sensitive metadata.

Hosted MDM connection setup belongs to
[Data Platform](../data-platform/SKILL.md#connection-urls-and-environment).

- Never inspect a credential file by redacting a pattern (`sed` or `grep` on `password =`): a missed pattern prints the secret.
  List key names only (`cut -d= -f1`, or a parser that returns keys). A plain-text password found in a client file is an
  audit finding: move that connection to a key pair.

## Development Commands

Read [COMMANDS.md](COMMANDS.md) for the exact command before a setup, Terraform or deploy step.

Before designing anything that runs inside Snowflake (a compute pool, a job service, a stage volume, Postgres reached
from a service), read [CONTAINER-SERVICES.md](CONTAINER-SERVICES.md): what a trial account refuses, the no-always-on
rule and the probe method.

## Image management

The Loader image workflow owns routine builds and publication: it builds from every `main` push, smokes the image, publishes to GHCR and ECR, and reads the ECR tag back. Loads only read the image; they never build or copy it.

Verify the newest `main` commit with `bash infra/load-pipeline/image-status.sh`; shortened commit tags are invalid. ECR publication requires the role output `github_actions_ecr_role_arn` from prod access Terraform and the repository variable `ECR_PUSH_ROLE_ARN`. When the variable is unset, the workflow publishes only to GHCR and AWS loads refuse the image. A green workflow does not prove ECR has the image; use the status script. If ECR publication fails, the operator-only fallback below copies the already-built image. To publish an earlier `main` commit, run the workflow for that commit.
`infra/scripts/cleanup-ecr-images.sh` prunes ECR: a dry run unless `--apply`, which keeps every tagged image, refuses while a load runs
and records who ran it and when. Add no non-AWS registry targets, SDKs, ODBC drivers or deployment steps to the image without an explicit architecture change.
The image carries the runtime environment and the repository's code, nothing else: the Rust toolchain, `uv`, `pip` upgrades, wheels and the project and lock files
stay in build stages, and a package enters the image only when code in it imports it (the seven wastes: a package nothing imports is inventory that every push,
pull and ECR copy pays for). A layer that deletes a file does not shrink the image, so build in an earlier stage and copy the result. Check a change's size with
the image's compressed size (the size ECR stores), not the unpacked one.

**Publishing from this machine (Mac or Windows).** When the build cannot publish (the role is not applied yet, or its ECR step failed), the operator copies the image
the build already made: from this skill's scripts folder run `uv run --with tzdata python publish_image.py` (in Terminal on a Mac, in PowerShell on Windows; the same
command, with a full 40-character commit after it to publish one other than main's newest). It builds nothing, so the image stays the one the build made. It needs Docker
(Docker Desktop with Linux containers on Windows), the AWS CLI signed in to the platform account, and `uv`. It refuses a commit that is not on `main` or that the build
has not built; it leaves an image already in ECR alone; it reads the ECR tag back before it says "published"; and it appends who ran it and when
to `image-publish.log` under `.local/share/edgartools` in the home folder (`--with tzdata` is what lets Windows write ET; without it the log says UTC).

## Sizing a worker runtime

Judge a cheaper profile on validated output (correctness, completeness,
idempotency across reruns, a matched control on the same input), never on
memory use or an exit code.
