# Apply store DDL and qualify Silver storage

Part of the `data-platform` skill: [SKILL.md](SKILL.md) says when to read this.

## Which database each store runs on

Each store refuses a database it does not run on, by one list in the code (`STORE_ENGINES` in
`bezalel/control_contract.py`); this table is that list, and a test holds the two equal. SQLite serves a throwaway Rules Database in tests.

| Store | PostgreSQL | MySQL | SQL Server | SQLite |
|---|---|---|---|---|
| `rules` | yes | yes | no | yes |
| `bookkeeping` | yes | yes | no | no |
| `change_journal` | yes | yes | yes | no |
| `mdm` | yes | yes | no | no |
| `rdm` | yes | yes | no | no |
| `silver` | yes | yes | no | no |

A silver column's type is store-neutral (`silver_type` in `bezalel/silver_writer/spec.py`); each store
spells it its own way where it differs (PostgreSQL: `double precision`, `bytea`, `jsonb`).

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

Use the operator's selected engine for each store: PostgreSQL, MySQL or SQL
Server Express. Resolve the connection's dialect and verify it matches that
selection before writing. For an all-three request, track each engine's
schema and domain state separately. Connectivity alone proves no schema or
merge capability. Preserve the selected engine when a command refuses it;
route the missing implementation to its owning engineering work instead of
substituting PostgreSQL.

A hosted instance is initialized in the order of the Edgar Intelligence initialize runbook; its schema and silver-table steps are this skill's.

Apply these six schemas into the databases [Setup](SKILL.md#0-setup) created: `mdm`, `rdm` and `silver` in the data
database, `bookkeeping` and `change_journal` in the control database, and `rules` in the config database. Read each command's `--help` before the
first use. The required initialization path uses the same logical schema
and supported command interface with a storage adapter for the selected
engine. [sql-writer](../sql-writer/SKILL.md) compiles portable tables and
queries; init owns installation, grants, checksums and readback.
MDM's shared merge behavior and storage-adapter requirements belong to
[MDM engineering](../mdm-engineering/SKILL.md#database-agnostic-merge-logic).

**Check support per store and build.** Connection acceptance does not establish
initialization or normal-caller support. Silver implements PostgreSQL and MySQL;
SQL Server Silver remains deferred. For every store, verify its selected-engine
init, restricted-role operations and populated recovery before claiming
readiness. Route a missing capability to engineering while leaving that target
incomplete; retain the selected engine instead of substituting PostgreSQL.

Use the owner connection and runtime-role arguments from
[Connection URLs and environment](SKILL.md#connection-urls-and-environment).
That section owns role provisioning and command-specific connection selection,
including the hosted Bookkeeping control group.

| Schema | Command |
|---|---|
| MDM | `bezalel mdm init --application-role <role>` |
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
| MDM | `bezalel/mdm/migrations/schema.sql` (the init stamp, PostgreSQL) and `bezalel/mastering/schema/<dialect>.sql` (the mastering tables) |
| RDM | `bezalel/rdm/migrations/schema.sql` and the numbered `[0-9]*.sql` files beside it, applied by `rdm init` in order (PostgreSQL); on MySQL, `mysql-v1.sql` and the later numbered `mysql-*.sql` files beside it, applied in order |
| Rules | `rules_used`, the registry (`mastering_policy`, `dataset_contract_version`), and a draft (`rule_draft`), written in Python (`bezalel/rules/db.py`) so one definition serves every dialect |
| Bookkeeping | `bezalel/bookkeeping/clean/migrations/schema.sql`, with `mysql-v1.sql` |
| Change Journal | `bezalel/change_journal/migrations/schema.sql`; `native/` holds one file per dialect |
| Silver, fixed part | `bezalel/silver_writer/schema/schema.sql`, with `mysql-v1.sql` |
| Silver, one table per source | `sources/<source>/silver-<table>.yaml` (and `rules/silver/`): a spec stewards review, registered as DDL by `deploy-silver.sh` for every dialect |

Then every committed silver table, with the login that owns silver (a hosted store's `deployer.env`):
`bash infra/scripts/deploy-silver.sh <local environment name | path to deployer.env>`. It registers each
`sources/*/silver-*.yaml` and `rules/silver/silver-*.yaml`; an unchanged spec changes nothing, a spec changed only
in its links or words is recorded over the held one, and any other changed one is refused (register it as a new table).

The runtime role exists, has no administrative privileges, and is not the
owner login. Done when the selected engine's recorded schema matches
the build, required objects and grants read back correctly, and restricted
runtime operations work. `bezalel doctor` shows the stores that
answer; it does not prove complete schemas or database-agnostic merging.

## Qualify Silver storage

Use retained applicable evidence and the normal installed caller on each selected
engine. Check owner-only initialization and registration, interrupted DDL repair,
configured partition indexes, populated reruns and restricted runtime rights.
Prove append/upsert/snapshot, quality, rollback, unchanged replay and actual master
lookup/refresh; an ID callback alone is not the real master-link boundary.

Test exact values through file parsing, binding **and readback**. An exact database
column cannot repair decimal digits already lost to a JSON float decoder. Include
nested JSON decimals, integer bounds and decimal-scale refusal independent of
Python's arithmetic context. Keep original key distinctions when an index uses a
prefix or digest; the full value remains authoritative.

Elapsed durations and calendar intervals are different contracts. MySQL Silver
currently preserves elapsed microseconds and does not support calendar-month/year
storage. Refuse unsupported forms atomically, retain source evidence and record
that engine's gap. Never silently turn a calendar month into a fixed day count.
Complete other independent qualification while that capability is deferred.
