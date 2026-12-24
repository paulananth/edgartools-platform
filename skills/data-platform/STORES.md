# Apply store DDL and qualify Silver storage

Part of the `data-platform` skill: [SKILL.md](SKILL.md) says when to read this.

## Which database each store runs on

Each store refuses a database it does not run on, by one list in the code (`STORE_ENGINES` in
`bezalel/control_contract.py`): every store runs on PostgreSQL, and SQLite also serves a throwaway Rules Database in
tests. Rules, specs, workers and the engine name no database. Another database arrives with its store module and its
tests together.

A silver column's type is store-neutral (`silver_type` in `bezalel/silver_writer/spec.py`); the store module spells
it (`double precision`, `bytea`, `jsonb`).

## Apply store DDL

**Store and source-table ownership are separate.** Data Platform owns store
schemas, shared Silver DDL and the generic `deploy-silver.sh` mechanism used
during store setup. Data Onboarding owns each new source's Silver spec and
first-time source-table creation/registration before its first load
([TARGETS.md](../data-onboarding/TARGETS.md)). Data Operations, loads, runs and
workers create no tables; a missing or mismatched table returns to the owner.
A temporary table of one session (a write's staging rows, a calculation's steps)
is not a persistent store table and is allowed.

Data-profiling writes a logical silver spec and applies none. MDM engineering
writes the MDM schema files and does not apply a profile's silver spec.

A hosted instance is initialized in the order of the Edgar Intelligence initialize runbook; its schema and silver-table steps are this skill's.

Apply these schemas into the databases [Setup](SKILL.md#0-setup) created: `mdm`, `rdm` and `silver` in the data
database, `bookkeeping` and `change_journal` in the control database, and `rules` in the config database. Read each command's `--help` before the
first use. Initialization uses the logical schema
and supported command interface. [sql-writer](../sql-writer/SKILL.md) compiles portable tables and
queries; init owns installation, grants, checksums and readback.
MDM's shared merge behavior and storage-adapter requirements belong to
[MDM engineering](../mdm-engineering/SKILL.md#database-agnostic-merge-logic).

**Check support per store and build.** Connection acceptance does not establish initialization or normal-caller
support. For every store, verify init, restricted-role operations and populated recovery before claiming readiness.

Use the owner connection and runtime-role arguments from
[Connection URLs and environment](SKILL.md#connection-urls-and-environment).
That section owns role provisioning and command-specific connection selection,
including the hosted Bookkeeping control group.

| Schema | Command |
|---|---|
| MDM | `bezalel mdm init --application-role <role>`; once silver's tables are registered, `bezalel mdm views`, the master views ([data-modeling GOLD](../data-modeling/GOLD.md)), again when an entity type or a masked identifier changes. The first run is the owner login's (the deployment group creates no schema); then hand `master` over (`provision_hosted_store.py`) |
| RDM | `bezalel rdm init --runtime-role <role>`, then `bezalel rdm reference`, the reference views ([data-modeling GOLD](../data-modeling/GOLD.md)); again when a code set is added or retired |
| Bookkeeping | `bezalel bookkeeping init --runtime-role <role>`, in the control database |
| Change Journal | `bezalel change-journal init --runtime-role <role>`, in the control database |
| Rules | `bezalel rules init --agent-role <role>`, in the config database |
| Silver | `bezalel silver init --runtime-role <role>` |

`init` is the whole step on a fresh store, and it brings an initialized one to current: it applies a schema file that arrives later and prints the
same checksums when nothing has. Only the Rules Database also has a `migrate` command.

**Where each table's shape is written.** Each store's definition sits beside the code that writes and initializes it (a silver
source's spec sits under `rules/`), so the two change in one commit. That file is the source: the Data Catalog's columns and the DDL a spec registers are
made from it, never edited by hand. Read the table's columns there, or in the Data Catalog for the published tables.

| Store | Definition |
|---|---|
| MDM | `bezalel/mdm/migrations/schema.sql` (the init stamp) and `bezalel/mastering/schema/postgresql.sql` (the mastering tables) |
| RDM | `bezalel/rdm/migrations/schema.sql` and the numbered `[0-9]*.sql` files beside it, applied by `rdm init` in order |
| Rules | The rules each run used, the registry and the rule drafts, written in Python (`bezalel/rules/db.py`) |
| Bookkeeping | `bezalel/bookkeeping/clean/migrations/schema.sql` |
| Change Journal | `bezalel/change_journal/migrations/schema.sql`; `native/postgresql-v1.sql` holds what follows it |
| Silver, fixed part | `bezalel/silver_writer/schema/schema.sql` |
| Silver, one table per source | `sources/<source>/silver-<table>.yaml` (and `rules/silver/`): a spec stewards review, registered as DDL by `deploy-silver.sh` |

Then every committed silver table, with the login that owns silver (a hosted store's `deployer.env`):
`bash infra/scripts/deploy-silver.sh <local environment name | path to deployer.env>`. It registers each
`sources/*/silver-*.yaml` and `rules/silver/silver-*.yaml`; an unchanged spec changes nothing, a spec changed only
in its links or words is recorded over the held one, and any other changed one is refused (register it as a new table).

The runtime role exists, has no administrative privileges, and is not the
owner login. Done when the recorded schema matches
the build, required objects and grants read back correctly, and restricted
runtime operations work. `bezalel doctor` shows the stores that
answer; it does not prove complete schemas or database-agnostic merging.

## Qualify Silver storage

Use retained applicable evidence and the normal installed caller. Check owner-only initialization and registration, interrupted DDL repair,
configured partition indexes, populated reruns and restricted runtime rights.
Prove append/upsert/snapshot, quality, rollback, unchanged replay and actual master
lookup/refresh; an ID callback alone is not the real master-link boundary.

Test exact values through file parsing, binding **and readback**. An exact database
column cannot repair decimal digits already lost to a JSON float decoder. Include
nested JSON decimals, integer bounds and decimal-scale refusal independent of
Python's arithmetic context. Keep original key distinctions when an index uses a
prefix or digest; the full value remains authoritative.

Elapsed durations and calendar intervals are different contracts. Never silently turn a calendar month into a fixed
day count.

## Rename a table or column in a held store

Rename in place: loading a renamed table again leaves it empty, since the Change Journal holds its files. Before the
store's owner runs anything: build a store from `main`, read both catalogs, and write the statements from their
difference; rehearse them on a copy of the held store's schema. Then, with no load running and no open run: take the
tables that change out of the mirror, run one transaction for each database that reads row counts before and after,
provision and init, and read the catalog again until it differs from the built store in nothing. Add the tables back
to the mirror, build Gold, and drop the views left under the old names. AutoOntology is synced last.
