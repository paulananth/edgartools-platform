# Database administration role: standards, security, backup and recovery, performance

Date: 2026-12-15. Scope: what a database administration (DBA) role covers, where each duty sits in this platform's skills today, and how one role should own four duties: (1) database standards, (2) security, (3) backup and recovery, (4) performance tuning. Stores are PostgreSQL-family, MySQL and SQL Server; hosted targets are Snowflake Postgres and Databricks Lakebase; local is PostgreSQL.

Conventions: **[S]** = sourced fact, with the URL and how it was read (read in full, read in part, or search summary only). **[R]** = recommendation, derived from the repo and the sources. **[G]** = gap in the repo, found by reading the cited file.

## 1. Sources and what was read

| Ref | Source | Status |
|---|---|---|
| S1 | PostgreSQL current docs, Continuous Archiving and PITR. https://www.postgresql.org/docs/current/continuous-archiving.html | Read (sections 25.3). |
| S2 | PostgreSQL docs, SQL Dump (pg_dump, pg_restore). https://www.postgresql.org/docs/current/backup-dump.html | Read. |
| S3 | PostgreSQL docs, Database Roles (role attributes). https://www.postgresql.org/docs/current/role-attributes.html | Read. Superuser and CONNECTION LIMIT quotes taken from this page. |
| S4 | PostgreSQL docs, Database Roles (overview). https://www.postgresql.org/docs/current/user-manag.html | Read in part (chapter introduction only). |
| S5 | PostgreSQL docs, pg_stat_statements. https://www.postgresql.org/docs/current/pgstatstatements.html | Read. |
| S6 | PostgreSQL docs, Routine Vacuuming. https://www.postgresql.org/docs/current/routine-vacuuming.html | Read. |
| S7 | PostgreSQL docs, Using EXPLAIN. https://www.postgresql.org/docs/current/using-explain.html | Read. |
| S8 | MySQL 8.4 Reference, Point-in-Time Recovery. https://dev.mysql.com/doc/refman/8.4/en/point-in-time-recovery.html | Read in part (intro). The binary-log subsection (S9) gives the recovery steps. |
| S9 | MySQL 8.4 Reference, Point-in-Time Recovery Using the Binary Log. https://dev.mysql.com/doc/refman/8.4/en/point-in-time-recovery-binlog.html | Read: source of PITR is binary logs after the full backup; binary logging is on by default in 8.4. Binary-log retention settings **not read** (section 7.4.4 not fetched). |
| S10 | Microsoft Learn, Recovery Models (SQL Server). https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/recovery-models-sql-server | Read. Table of RPO/RTO effect per model. |
| S11 | Microsoft Learn, verify backups (SQL Server). https://learn.microsoft.com/en-us/sql/relational-databases/backup-restore/verify-backups-sql-server | **Not read**: 404 at the URL tried. |
| S12 | Snowflake Postgres, point-in-time recovery. https://docs.snowflake.com/en/user-guide/snowflake-postgres/postgres-point-in-time-recovery | Read: PITR creates a fork; retention "10 day"; a fork is isolated from its origin. |
| S13 | Databricks Lakebase, point-in-time restore (Autoscaling). https://docs.databricks.com/aws/en/oltp/projects/point-in-time-restore.md | Read: restore creates a new branch; window 2 to 30 days, default 7; existing connections unaffected. |
| S14 | Databricks Lakebase, backup methods and child-instance recovery (Provisioned). https://docs.databricks.com/aws/en/oltp/projects/backup-methods | Search summary only, not fetched. The 2 to 35 day window and one child instance at a time are **unverified**. |
| S15 | NIST SP 800-53 Rev. 5, CP-9 System Backup and CP-10. https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final | **Not read**: 503 at fetch time. Control names only, from a search result. |
| S16 | NIST SP 800-34 Rev. 1, Contingency Planning Guide. https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final | Search result only; the document's testing and backup sections **not read**. |
| S17 | AICPA 2017 Trust Services Criteria, A1.2 and A1.3 (availability). | **Not read in primary form.** A1.2 "backup and recovery infrastructure" and A1.3 "recovery testing" come from third-party guides summarised by search (no URL is cited here). Re-check against the AICPA text before an audit citation. |
| S18 | ISO/IEC 27040:2024 Storage security. https://www.iso.org/standard/80194.html | Search result: scope is stored and in-transit data, devices, media and end-of-life handling. **Backup clauses not confirmed.** |
| S19 | CIS PostgreSQL 17 Benchmark v1.0.0. https://www.cisecurity.org/benchmark/postgresql | Search result: the benchmark exists, free PDF for non-commercial use. **Its recommendations not read.** |
| S20 | DAMA International, DMBOK, DBA role. | **Not read in primary form.** Only a secondary quotation (DATAVERSITY) is available: a DBA is "a database maintainer ... a custodian of all database changes". Source to re-check: https://www.dataversity.net/what-is-a-database-administrator-dba/ |
| S21 | Snowflake Postgres and Lakebase limits for connection counts, extensions and parameters. | **Not read.** Section 6 marks these as open. |

Not fetched in this pass because they were not needed for the recommendation: the SOX text (SEC rule pages) and CIS recommendation text. Do not cite them as read.

## 2. What a DBA role covers

The four duties are the common core of DBA descriptions. A DBA is a maintainer who keeps data accurate and consistent through its life cycle, and the custodian of database changes [S20, secondary]. The operational core is: configuration and standards, access control, backup and recovery, and performance [S20 secondary; S2, S6, S7 for PostgreSQL mechanics].

Mechanics that each duty needs, by store:

| Duty | PostgreSQL-family | MySQL | SQL Server | Hosted target |
|---|---|---|---|---|
| Backup types | Logical dump (`pg_dump`, custom format restored with `pg_restore`) [S2]; file-system base backup with WAL archive for PITR [S1] | Full backup plus binary logs for PITR [S8, S9] | Full, differential and log backups; log backups need FULL recovery [S10] | Snowflake Postgres: PITR fork, 10-day retention [S12]; Lakebase Autoscaling: PITR branch, 2 to 30 days [S13] |
| Point-in-time | Base backup plus archived WAL, replayed to a target time [S1] | Replay binary logs after the full backup [S8, S9] | Only under FULL recovery; SIMPLE allows restore only to the end of a backup [S10] | Fork or branch at a timestamp inside the window [S12, S13] |
| Restore test | A dump is a snapshot at the time pg_dump began; restore must be checked, not assumed [S2] | Not read | Verification is not the same as a restore test (S11 not read; claim unverified) | Restore into a new fork or branch, then check counts [S12, S13] |
| Role model | Roles act as users, groups or both; LOGIN is an attribute; CONNECTION LIMIT per role; a superuser bypasses permission checks [S3, S4] | Not read | Not read | Snowflake keeps credential policy only inside a schema (repo, aws-snowflake-operations) |
| Statistics and maintenance | Autovacuum is on by default; ANALYZE is not run for every table kind (foreign and partitioned tables are excluded); wraparound protection runs even when autovacuum is off [S6] | Not read | Not read | Not read |
| Plan and cost | EXPLAIN ANALYZE executes the statement and its side effects; compare estimated and actual rows [S7] | Not read | Not read | Not read |
| Statement statistics | `pg_stat_statements` needs `shared_preload_libraries` and a restart; it replaces literals with `$1` [S5] | Not read | Not read | Not read |

[D] The DBA duties are the same across stores, and the mechanics differ. A standard therefore names the duty and the outcome, and each store's skill names its own mechanics (repo rule: database neutral, CLAUDE.md "Database neutral").

## 3. Today's owners in this repo

Each row names the file and line that owns the duty today.

### 3.1 Standards

| Duty | Owner today | Pointer |
|---|---|---|
| Version pinning rule ("no version-specific implementation") | CLAUDE.md | CLAUDE.md:230-232 |
| Database neutral rule (no database syntax in rules) | CLAUDE.md | CLAUDE.md:235-238 |
| Number types (BIGINT, NUMBER, no FLOAT) | CLAUDE.md | CLAUDE.md:246-256 |
| Naming (a table is named for its meaning, the source's own term) | data-modeling | skills/data-modeling/NAMING.md |
| Type mapping to a store | sql-writer compiles; the spelling choice is the library's | skills/sql-writer/SKILL.md:39 |
| Store DDL ownership (Data Platform owns store schemas and shared Silver DDL) | data-platform | skills/data-platform/STORES.md:22-30 |
| DDL applied only through the owning migration | sql-writer, pointing at data-platform | skills/sql-writer/SKILL.md:68, :85 |
| Schema ownership (store_owner group; deployer owns every store object) | data-platform | skills/data-platform/CONNECTIONS.md:88 |
| Change control (ticket, code-defined access, protected branch) | access-audit as a check | skills/access-audit/SKILL.md:108 (CHG) |

[G1] No skill states the database standards as one list: types, naming, schema ownership, DDL and version rules sit in CLAUDE.md, data-modeling, data-platform and sql-writer. A reviewer must read four places to answer "is this DDL allowed". The standard for a change to a store's schema is in data-platform, and the rule that DDL runs only through the owner is repeated in sql-writer.

### 3.2 Security

| Duty | Owner today | Pointer |
|---|---|---|
| Login and role design, grants, provisioning script | data-platform (owner duty, the owner env file) | skills/data-platform/CONNECTIONS.md:84-90 |
| Hosted identities (key-pair service users, no admin in agents) | aws-snowflake-operations | skills/aws-snowflake-operations/SKILL.md:212-215 |
| Restoring grants after drift | production-support, pointing at the provisioning script | skills/production-support/SKILL.md:109 |
| Least-privilege and secret hygiene checks | access-audit (independent auditor) | skills/access-audit/SKILL.md:27, :92-109 |
| Monitoring logins | database-monitoring (reader role) | skills/database-monitoring/SKILL.md:16-25 |
| Secret rotation, deletion and restore of the loader secret | data-operations | skills/data-operations/HOSTED-LOADS.md:117-128 |
| Engine guard settings (connection limit, timeouts, work_mem) | data-operations, by pointer from access-audit | skills/access-audit/SKILL.md:143 |

[D] Security is split by role. The builder (who creates logins) is data-platform and the operator; the checker is access-audit, which must be independent (its own IND objective). Keep that split: the DBA owns the design and access-audit keeps the check. The DBA must not become the auditor of its own design.

[G2] Who owns a role's attributes (LOGIN, CONNECTION LIMIT, statement timeouts) is split between data-platform, data-operations and access-audit (line 143 points a PostgreSQL role guard to data-operations). A role change has no single owner.

### 3.3 Backup and recovery

| Duty | Owner today | Pointer |
|---|---|---|
| Hosted backup before a reset: one `pg_restore`-listable dump per store, or a written waiver | data-operations (reset) | skills/data-operations/HOSTED-RESET.md:23, :62, :89 |
| Local backup, copy and restore of the shared local store | data-platform (local testing) | skills/data-platform/LOCAL-TESTING.md:27-35 |
| Local metadata store dump, validated with `pg_restore --list` | openmetadata | skills/openmetadata/LOCAL-SERVER.md:161 |
| Dropping a hosted store (no undrop, no backup unless one is taken) | aws-snowflake-operations | skills/aws-snowflake-operations/SKILL.md:163 |
| Snowflake Postgres: `DROP POSTGRES INSTANCE` deletes all data | aws-snowflake-operations | skills/aws-snowflake-operations/SKILL.md:163 |

[G3] No skill states RPO (how much data may be lost), RTO (how long a restore may take), a backup schedule, retention, or a restore-test cadence for any hosted store. The only backup rule is the reset gate: a dump must exist or the operator waives it (HOSTED-RESET.md:62). The Snowflake Postgres PITR window (10 days, S12) and the Lakebase window (2 to 30 days, S13) appear in no repo file, so no one can say which points in time are recoverable.

[G4] Recovery is the reset path and the local copy path. Nothing covers an unplanned restore of a hosted store, a PITR fork, or proof that a backup restores (S10: a backup is recoverable only to a point its log covers).

### 3.4 Performance

| Duty | Owner today | Pointer |
|---|---|---|
| Estimate a run before it starts; tune a slow step from measurements | performance-tuning | skills/performance-tuning/SKILL.md:13-47 |
| Read-only observation of locks, sessions, costly statements, memory | database-monitoring (no change, no vacuum, no setting) | skills/database-monitoring/SKILL.md:16-25 |
| Indexes, lookups and plan checks for MDM merge queries (`eq_ref`, no table scan) | mdm-engineering | skills/mdm-engineering/SKILL.md:242-290 |
| Statement rendering (no tuning) | sql-writer | skills/sql-writer/SKILL.md:83 |
| Per-step timing and profile of a load | data-operations | skills/data-operations/TIMING-REPORTS.md; SKILL.md "measure a slow load" |
| Worker counts and lanes | data-operations | skills/data-operations/SKILL.md; skills/production-support/SKILL.md |

[G5] Nobody owns the store-level maintenance policy. database-monitoring says it never vacuums or changes a setting (skills/database-monitoring/SKILL.md:18-25), and no other skill names a vacuum, ANALYZE, statistics refresh, `pg_stat_statements` enablement or a per-engine equivalent. PostgreSQL's autovacuum is on by default and does not analyze every table kind [S6]: a silent gap until a store grows. The same gap exists for MySQL and SQL Server [not read].

[G6] Index policy is split. mdm-engineering owns the indexes a merge needs (skills/mdm-engineering/SKILL.md:242-290), performance-tuning hands indexes to mdm-engineering (skills/performance-tuning/SKILL.md:44-45), and data-operations owns load timing. No one owns the index inventory across the stores: which indexes exist, which are unused, and what a new one costs on the hosted instance. EXPLAIN checks are written into the MDM test (skills/mdm-engineering/SKILL.md:267) but no one owns running EXPLAIN ANALYZE against a hosted store, which executes the statement [S7].

[G7] Overlap: slow-step diagnosis is in three skills. production-support diagnoses, database-monitoring reads, performance-tuning measures and tunes. Each says it hands off; the handoffs are correct but nobody holds the store-level answer.

## 4. Recommendation

[R] One role: `skills/database-administration/SKILL.md`, a new skill that owns the four duties as sections, with one reference file for recovery. Keep it small. It states the rule and the method for each duty, and it names the store's mechanics in the store's own skill. It holds no list of tables, no ticket numbers and no dates (repo rule, "No ticket numbers in skills" and "Skills hold no lists").

What the skill owns:

1. **Standards.** Points to CLAUDE.md for the version, database-neutral and number rules, and to data-modeling for naming. It states the DDL rule once: a change to a store's schema is applied by the owner named in data-platform STORES.md. sql-writer keeps its one pointer.
2. **Security.** The design of logins and roles: which login exists, its attributes, its grants, its secrets and rotation schedule. It owns the design and the provisioning call. access-audit stays the independent checker (its IND objective), and the DBA skill links to its objectives rather than copying them.
3. **Backup and recovery.** Owns RPO and RTO per store, the backup type per store (dump, base backup with WAL, binary log, PITR fork or branch), retention, and a restore-test cadence. Recovery is run by data-operations (reset) and aws-snowflake-operations (hosted store drop); the DBA skill sets the policy they follow.
4. **Performance.** Owns the store-level maintenance policy (statistics, vacuum or equivalent, index inventory, statement statistics) and the rule that a change to a hosted store's plan or index is measured before and after. performance-tuning keeps the estimate and tune method; database-monitoring keeps its read-only role; mdm-engineering keeps merge-query index design.

Hosted and local split: hosted stores use the provider's PITR (fork or branch) plus a dump before a reset; local uses an ordinary dump and copy (LOCAL-TESTING.md:27). The DBA skill states this once and names both.

### 4.1 RACI

R = does the work, A = accountable for the outcome (one per row), C = consulted before the change, I = informed after.

| Activity | database-administration (new) | data-platform | aws-snowflake-operations | access-audit | database-monitoring | data-operations | production-support | sql-writer | mdm-engineering | performance-tuning |
|---|---|---|---|---|---|---|---|---|---|---|
| Naming, types, number rules | A | I | I | I | - | - | - | C | C | - |
| Store DDL and schema ownership | A | R | C | I | - | I | - | C | C | - |
| Version and database-neutral rules | A | C | - | I | - | - | - | C | C | - |
| Login and role design, grants | A | R | C | I | - | C | C | - | - | - |
| Secret rotation and restore of a secret | A | C | R | I | - | R | - | - | - | - |
| Access check (least privilege, logging) | C | C | C | A/R | C | I | I | - | - | - |
| Backup type, RPO, RTO, retention | A | C | R (hosted operations) | I | - | R (reset dump) | C | - | - | - |
| Restore test and PITR fork | A | C | R | I | - | C | C | - | - | - |
| Dropping a hosted store | C | C | R | I | - | C | - | - | - | - |
| Statistics, vacuum, statement stats policy | A | C | C | - | C | I | I | - | - | C |
| Index inventory and plan check | A | - | C | - | C | I | I | C | R (merge indexes) | C |
| Slow-step measurement and tuning | C | - | - | - | C | R (load timing) | C | - | C | R |
| Read-only observation | I | - | C | I | R | I | C | - | - | - |
| Incident diagnosis | I | - | I | - | C | C | R | - | - | - |

[R] Where the RACI puts two R in a row (backup restore test, login secret), the first R is the one that acts and the second acts on the first's instruction; it is not a second owner.

## 5. Gaps and overlaps (summary with pointers)

| # | Gap or overlap | Where | Fix |
|---|---|---|---|
| G1 | Standards split across four files | CLAUDE.md:230-256; data-modeling/NAMING.md; data-platform/STORES.md:22; sql-writer/SKILL.md:68 | DBA skill states the rule; others point to it |
| G2 | Role attributes split across three skills | data-platform/CONNECTIONS.md:84-90; access-audit/SKILL.md:143; data-operations | DBA owns the design; access-audit checks |
| G3 | No RPO, RTO, retention, schedule or restore test | data-operations/HOSTED-RESET.md:62; data-platform/LOCAL-TESTING.md:27-35 | DBA owns the policy; RECOVERY.md |
| G4 | No unplanned restore path for a hosted store | aws-snowflake-operations/SKILL.md:163 | Add PITR fork or branch procedure owned by aws-snowflake-operations, policy by DBA |
| G5 | No owner of vacuum or statistics or statement stats | database-monitoring/SKILL.md:18-25 (never vacuums) | DBA owns the policy; database-monitoring keeps reading |
| G6 | Index inventory has no owner | mdm-engineering/SKILL.md:242-290; performance-tuning/SKILL.md:44-45 | DBA owns the inventory; mdm-engineering designs merge indexes |
| G7 | Slow-step diagnosis in three skills | production-support, database-monitoring, performance-tuning | Leave the handoffs; DBA holds the store-level answer |

## 6. Ranked first changes

1. **Create `skills/database-administration/SKILL.md`** with four sections (standards, security, recovery, performance), a pointer line in CLAUDE.md's "Skills and guides" list, and a `skills/README.md` entry. Smallest change that gives one owner.
2. **Write the RPO, RTO, retention and restore-test policy** for each hosted store, in RECOVERY.md, with the provider's PITR windows as the numbers (10-day Snowflake Postgres fork [S12]; the Lakebase window once S14 is read). Closes G3 and G4.
3. **Move the DDL rule and the role-attribute design** into the DBA skill; leave one pointer in data-platform STORES.md and sql-writer. Closes G1 and G2 without changing the checks.
4. **Add a store maintenance section**: statistics and vacuum equivalents per engine, and the statement-statistics extension, with a read-only check in access-audit's objectives. Read S21 and the MySQL and SQL Server maintenance pages first; they are not read yet. Closes G5.
5. **Add an index inventory and an EXPLAIN ANALYZE rule for hosted stores** (EXPLAIN runs the statement [S7]: use a rolled-back transaction or a disposable store). Closes G6.
6. **Re-read the open sources** (S11, S15, S16, S17, S18, S19, S20, S14, S21) before any of the above is cited in a skill; the skill cites a source only after it was read.

## 7. Gaps in this research

- Not read: NIST SP 800-53 CP-9 and CP-10 text (S15), SP 800-34 testing sections (S16), AICPA A1.2 and A1.3 (S17), ISO/IEC 27040 backup clauses (S18), CIS PostgreSQL recommendations (S19), DAMA DMBOK DBA text (S20), SQL Server verify page (S11), MySQL binary-log retention (S9), Lakebase provisioned window (S14).
- Not covered for MySQL and SQL Server maintenance and statistics: no sources read.
- Snowflake Postgres and Lakebase connection limits, extensions and parameter settings are not read (S21), so no store limit is stated here.
- SOX: no SEC or PCAOB text read. Any SOX citation must be read first.
