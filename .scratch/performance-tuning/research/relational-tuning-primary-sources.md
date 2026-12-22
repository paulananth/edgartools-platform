# Relational store performance tuning: primary-source findings

Scope: PostgreSQL (current docs), MySQL 8.4 reference manual, Microsoft SQL Server docs (ver17 pages). Every claim cites the page that owns it. Quotes are short and taken from the fetched page text. "not found" means the fetched page did not state it; nothing was inferred. Snowflake was not fetched (no general principle was needed).

Fetch date: 2026-12-21. Several pages were read in parts; the page text is the one served on that date.

## Database-neutral rules this supports

1. **Find missing indexes from measured statistics, not guesses.** PostgreSQL uses per-table and per-index scan counters (https://www.postgresql.org/docs/current/monitoring-stats.html); MySQL uses performance_schema via sys views (https://dev.mysql.com/doc/refman/8.4/en/sys-schema.html); SQL Server's missing-index DMVs are "one of several sources" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions).
2. **Treat engine index suggestions as candidates, never as final DDL.** SQL Server says suggestions "aren't prescriptions to create indexes exactly as suggested" and "aren't tested or updated after query execution" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions). Check existing indexes for overlap first (same page, "Review missing indexes and existing indexes for overlap").
3. **Every index costs writes and space.** SQL Server: each index "adds overhead for inserts, updates, and deletes, and might require maintenance" (same page). PostgreSQL: "Multicolumn indexes should be used sparingly" and an index on a single column "saves space and time" (https://www.postgresql.org/docs/current/indexes-multicolumn.html).
4. **Put equality-constrained columns first in multicolumn keys.** PostgreSQL: "equality constraints on leading columns ... will always be used to limit the portion of the index that is scanned" (https://www.postgresql.org/docs/current/indexes-multicolumn.html). MySQL: "any leftmost prefix of the index can be used" (https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html). SQL Server: "generally equality columns should be put before the inequality columns" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions).
5. **Index the referencing columns of a foreign key yourself on PostgreSQL and SQL Server; MySQL creates it.** PostgreSQL: a foreign key declaration "does not automatically create an index on the referencing columns" (https://www.postgresql.org/docs/current/ddl-constraints.html). SQL Server: "creating a foreign key constraint doesn't automatically create a corresponding index" (https://learn.microsoft.com/en-us/sql/relational-databases/tables/primary-and-foreign-key-constraints). MySQL InnoDB: the index "is created on the referencing table automatically if it does not exist" (https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html).
6. **Run EXPLAIN ANALYZE only where the statement's execution is acceptable; wrap writes in a rolled-back transaction.** PostgreSQL: "the statement is actually executed when the ANALYZE option is used" and for data-changing statements use BEGIN / EXPLAIN ANALYZE / ROLLBACK (https://www.postgresql.org/docs/current/sql-explain.html). MySQL: "EXPLAIN ANALYZE runs a statement" (https://dev.mysql.com/doc/refman/8.4/en/explain.html). SQL Server: an estimated plan is shown "without running the query"; an actual plan comes after the query runs (https://learn.microsoft.com/en-us/sql/relational-databases/performance/display-an-actual-execution-plan).
7. **Keep optimizer statistics current; the engine's automation is on by default but not complete.** PostgreSQL autovacuum runs ANALYZE "whenever the content of a table has changed sufficiently" (https://www.postgresql.org/docs/current/routine-vacuuming.html). MySQL: after major changes to indexed column data, run ANALYZE TABLE because "statistics are not recalculated periodically" (https://dev.mysql.com/doc/refman/8.4/en/analyze-table.html). SQL Server: keep AUTO_UPDATE_STATISTICS on (https://learn.microsoft.com/en-us/sql/relational-databases/statistics/statistics).
8. **Use exact decimal types for money and exact values; never floating point.** PostgreSQL: numeric "is especially recommended for storing monetary amounts" (https://www.postgresql.org/docs/current/datatype-numeric.html). MySQL: DECIMAL is "exact value", FLOAT/DOUBLE "approximate value" (https://dev.mysql.com/doc/refman/8.4/en/numeric-type-syntax.html). SQL Server: float and real are "approximate" and "don't use these data types when exact numeric behavior is required" (https://learn.microsoft.com/en-us/sql/t-sql/data-types/float-and-real-transact-sql).
9. **Use 64-bit integers where the range may exceed 32 bits.** PostgreSQL: bigint is "designed to be used when the range of the integer type is insufficient" (https://www.postgresql.org/docs/current/datatype-numeric.html). MySQL: BIGINT signed range is -9223372036854775808 to 9223372036854775807 (https://dev.mysql.com/doc/refman/8.4/en/numeric-type-syntax.html).
10. **Measure before and after on the same data with the plan and timing.** SQL Server: check the change with Query Store tracked queries and whether "the optimizer is using your new or modified index" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions). PostgreSQL: pg_stat_statements ranks statements by total_exec_time (https://www.postgresql.org/docs/current/pgstatstatements.html). A single cross-engine before/after protocol: not found as one statement in the fetched pages.

## 1. Finding a missing index

### PostgreSQL
- `pg_stat_user_tables` is "Same as `pg_stat_all_tables`, except that only user tables are shown" (https://www.postgresql.org/docs/current/monitoring-stats.html).
- `pg_stat_all_tables.seq_scan`: "Number of sequential scans initiated on this table" (https://www.postgresql.org/docs/current/monitoring-stats.html).
- `pg_stat_all_indexes.idx_scan`: "Number of index scans initiated on this index"; the page notes each index search increments it, so it "can exceed the number of index scan node executions" (https://www.postgresql.org/docs/current/monitoring-stats.html).
- `pg_stat_user_indexes`: "Same as `pg_stat_all_indexes`, except that only indexes on user tables are shown" (https://www.postgresql.org/docs/current/monitoring-stats.html). The page says per-index statistics "are particularly useful to determine which indexes are being used and how effective they are."
- Unused-index rule with a threshold: not found in the fetched text.
- `pg_stat_statements`: "tracking planning and execution statistics of all SQL statements executed by a server"; columns `calls`, `total_exec_time`, `mean_exec_time` in milliseconds (https://www.postgresql.org/docs/current/pgstatstatements.html). It needs shared memory "proportional to pg_stat_statements.max" (same page). `track_planning` "may incur a noticeable performance penalty" (same page).
- Index warnings: multicolumn "should be used sparingly" and "more than three columns are unlikely to be helpful" (https://www.postgresql.org/docs/current/indexes-multicolumn.html). Partial index: an index "built over a subset of a table," useful to omit a common value that is never searched, which "keeps it smaller and speeds up updates" (https://www.postgresql.org/docs/current/indexes-partial.html). Covering: `INCLUDE` adds payload columns; "there is little point in including payload columns in an index unless the table changes slowly" (https://www.postgresql.org/docs/current/indexes-index-only-scans.html). Index-only scans need the visibility map: "it will be a win only if a significant fraction of the table's heap pages have their all-visible map bits set" (same page).

### MySQL
- `sys.statements_with_full_table_scans` and `sys.schema_tables_with_full_table_scans` report full table scans; `sys.schema_unused_indexes` reports unused indexes (https://dev.mysql.com/doc/refman/8.4/en/sys-schema.html).
- The sys schema "helps DBAs and developers interpret data collected by the Performance Schema" (same page). The fetched page states no overhead warning: not found.
- Unused-index window or threshold: not found on the overview page; the per-view page was not fetched.
- Multicolumn: a leftmost prefix is used; `(col2)` and `(col2, col3)` cannot use an index on `(col1, col2, col3)` for lookups (https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html).

### SQL Server
- Missing-index DMVs: `sys.dm_db_missing_index_group_stats`, `sys.dm_db_missing_index_groups`, `sys.dm_db_missing_index_details`, `sys.dm_db_missing_index_columns` (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions).
- `sys.dm_db_missing_index_details.equality_columns`, `inequality_columns`, `included_columns` (https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-missing-index-details-transact-sql).
- Limitations stated by the owning page: suggestions are "based on estimates made during the optimization of a single query, prior to query execution"; they "aren't tested or updated after query execution"; only "nonclustered disk-based rowstore indexes"; "Unique and Filtered indexes aren't suggested"; "Key columns are suggested, but the suggestion doesn't specify an order"; "SQL Server performs no cost-benefit analysis" for included columns; "Suggestions are gathered for a maximum of 600 missing index groups"; "Cost information is less accurate for queries involving only inequality predicates"; "Suggestions aren't made for trivial query plans" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions).
- Reset: the DMV data "is kept only until the database engine is restarted" (https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-missing-index-details-transact-sql). Also cleared by "instance restarts, failovers, and setting a database offline" and by table metadata change (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions). Query Store can persist them (same page).
- Column order: "order them based on their selectivity: list the most selective columns first" (same page). Included columns: "The order of included columns doesn't affect query performance" (same page).

### Where they agree and differ (section 1)
- Agree: an engine-side counter or suggestion is evidence, and each index costs writes and maintenance (PostgreSQL multicolumn page; SQL Server tuning page).
- Agree: leading columns of a multicolumn key decide usability (PostgreSQL, MySQL).
- Differ: PostgreSQL and MySQL expose usage counters over time; SQL Server's suggestions are optimizer estimates that reset on restart and exclude unique and filtered indexes.
- Differ: MySQL and PostgreSQL state reset behaviour of counters is not on the pages fetched here (PostgreSQL counter reset: not found in fetched text).

## 2. Reading a plan safely

- **PostgreSQL:** "the statement is actually executed when the ANALYZE option is used. Although EXPLAIN will discard any output that a SELECT would return, other side effects of the statement will happen as usual" (https://www.postgresql.org/docs/current/sql-explain.html). For INSERT, UPDATE, DELETE, MERGE, CREATE TABLE AS or EXECUTE, the documented approach is `BEGIN; EXPLAIN ANALYZE ...; ROLLBACK;` (same page).
- **MySQL:** "EXPLAIN ANALYZE runs a statement and produces [EXPLAIN] output along with timing and additional, iterator-based, information about how the optimizer's expectations matched the actual execution" (https://dev.mysql.com/doc/refman/8.4/en/explain.html). It "always uses the TREE output format"; TRADITIONAL or JSON with ANALYZE raises an error (same page). Introduction version: not found on the fetched page (the page documents 8.4 behaviour only).
- **SQL Server:** the estimated plan is shown "without running the query"; "execute the query and display an actual execution plan" gives "runtime information, such as actual resource usage metrics and runtime warnings" (https://learn.microsoft.com/en-us/sql/relational-databases/performance/display-an-actual-execution-plan). Requires SHOWPLAN permission (same page).
- Agreement: estimate without running (PostgreSQL EXPLAIN without ANALYZE, MySQL EXPLAIN, SQL Server estimated plan) versus actual run with ANALYZE (PostgreSQL, MySQL) or actual plan (SQL Server). Rule: run the actual-plan form only where the run is safe; for writes, roll back (PostgreSQL) or use a disposable copy.
- Differ: rollback guidance is stated by PostgreSQL; MySQL and SQL Server pages fetched do not state a rollback recipe (not found).

## 3. Statistics upkeep and bloat

### PostgreSQL
- Planner: "The PostgreSQL query planner relies on statistical information about the contents of tables" and "It is important to have reasonably accurate statistics" (https://www.postgresql.org/docs/current/routine-vacuuming.html).
- Autovacuum: "will automatically issue ANALYZE commands whenever the content of a table has changed sufficiently"; it "schedules ANALYZE strictly as a function of the number of rows inserted or updated" (same page). Exceptions: foreign and partitioned tables are not analyzed by autovacuum (same page).
- Bloat: "an UPDATE or DELETE of a row does not immediately remove the old version of the row"; VACUUM "removes dead row versions in tables and indexes and marks the space available for future reuse," and "will not return the space to the operating system" except for empty trailing pages (same page).
- `pg_stat_all_tables.n_dead_tup`: "Estimated number of dead rows"; `last_autoanalyze` gives the last autovacuum analyze time (https://www.postgresql.org/docs/current/monitoring-stats.html).

### MySQL
- With InnoDB persistent statistics (`innodb_stats_persistent` "is enabled by default"): statistics are stored and persist across restarts (https://dev.mysql.com/doc/refman/8.4/en/innodb-persistent-stats.html).
- Run ANALYZE TABLE "after loading data," when "up-to-date statistics are required immediately," when `innodb_stats_auto_recalc` is disabled, and "on a schedule at times of low activity" (same page).
- ANALYZE TABLE "determines index cardinality by performing random dives on each of the index trees"; "repeated runs ... could produce different numbers" (https://dev.mysql.com/doc/refman/8.4/en/analyze-table.html).
- Histograms: `ANALYZE TABLE ... UPDATE HISTOGRAM` stores value distributions separately; a plain ANALYZE TABLE leaves them unaffected (same page).
- Bloat / space reclaim (MySQL OPTIMIZE TABLE): not fetched.

### SQL Server
- Auto create: the optimizer "creates statistics on individual columns in the query predicate, as necessary" when AUTO_CREATE_STATISTICS is on; those names start with `_WA` (https://learn.microsoft.com/en-us/sql/relational-databases/statistics/statistics).
- Auto update: "the Query Optimizer determines when statistics might be out-of-date and updates them when a query uses them" (same page). If AUTO_UPDATE_STATISTICS is OFF, "Plans continue to use the out-of-date statistics objects" (same page).
- Manual: `UPDATE STATISTICS` and `sp_updatestats` exist; keep AUTO_UPDATE_STATISTICS ON when using them (same page). Rebuilding an index does not change data distribution, so it needs no statistics update (same page).
- Thresholds: the page mentions trace flag 2371 for large tables; exact thresholds are on the AUTO_UPDATE_STATISTICS option page, not fetched.

### Where they agree and differ (section 3)
- Agree: an automatic analyze runs on data change, and a manual analyze after bulk change is a documented practice (PostgreSQL, MySQL, SQL Server).
- Differ: PostgreSQL has a dead-row vacuum; MySQL InnoDB and SQL Server pages fetched do not describe a dead-row vacuum (not found).

## 4. Data type choice

- **PostgreSQL:** integers: smallint -32768 to +32767, integer -2147483648 to +2147483647, bigint -9223372036854775808 to +9223372036854775807. "The type integer is the common choice"; smallint "is generally only used if disk space is at a premium" (https://www.postgresql.org/docs/current/datatype-numeric.html). numeric: "especially recommended for storing monetary amounts and other quantities where exactness is required" (same page). real/double precision: "Inexact means that some values cannot be converted exactly" (same page).
- **MySQL:** DECIMAL "A packed 'exact' fixed-point number"; FLOAT "a small (single-precision) floating-point number"; DOUBLE "a normal-size (double-precision)" (https://dev.mysql.com/doc/refman/8.4/en/numeric-type-syntax.html). BIGINT signed range -9223372036854775808 to 9223372036854775807 (same page).
- **SQL Server:** decimal/numeric "fixed precision and scale"; precision 1 to 38; "When maximum precision is used, valid values are from -10^38 + 1 through 10^38 - 1" (https://learn.microsoft.com/en-us/sql/t-sql/data-types/decimal-and-numeric-transact-sql). float/real "approximate numeric data types ... don't use these data types when exact numeric behavior is required. Examples ... are financial or business data"; "Avoid using float or real columns in WHERE clause search conditions, especially the = and <> operators" (https://learn.microsoft.com/en-us/sql/t-sql/data-types/float-and-real-transact-sql). SQL Server integer range (bigint): not fetched in this run.
- Native date/time vs text: not found in the fetched pages (not fetched for PostgreSQL datetime, MySQL DATE/DATETIME, SQL Server date/datetime2).
- Agreement: exact decimal for money, float is approximate (all three). Integer width: PostgreSQL and MySQL both give 64-bit bigint ranges; the rule "64-bit for counters" is consistent with both.

## 5. Foreign keys and indexing the referencing column

- **PostgreSQL:** "the declaration of a foreign key constraint does not automatically create an index on the referencing columns" (https://www.postgresql.org/docs/current/ddl-constraints.html). The referenced side already has an index because it must be a primary key, unique constraint, or non-partial unique index (same page). Whether to index: not stated as a rule on this page.
- **MySQL InnoDB:** "MySQL requires indexes on foreign keys and referenced keys so that foreign key checks can be fast and not require a table scan" and "Such an index is created on the referencing table automatically if it does not exist" (https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html). It "might be silently dropped later if you create another index that can be used to enforce the foreign key constraint" (same page). For ALTER TABLE, the page advises creating the index first.
- **SQL Server:** "Unlike primary key constraints, creating a foreign key constraint doesn't automatically create a corresponding index. However, manually creating an index on a foreign key is often useful" because "Foreign key columns are frequently used in join criteria" (https://learn.microsoft.com/en-us/sql/relational-databases/tables/primary-and-foreign-key-constraints). The page says the index "isn't required."
- Agreement: index the referencing columns explicitly, with the leading column matching the FK's join use. Differ: MySQL creates it, PostgreSQL and SQL Server do not.

## 6. Measured before/after method

- **SQL Server:** after a change, use Query Store "to identify queries with missing index requests," note the `query_id`, and use Tracked Queries "to check if execution plans have changed ... and if the optimizer is using your new or modified index" (https://learn.microsoft.com/en-us/sql/relational-databases/indexes/tune-nonclustered-missing-index-suggestions).
- **PostgreSQL:** EXPLAIN ANALYZE shows actual time per node (https://www.postgresql.org/docs/current/sql-explain.html); pg_stat_statements gives per-statement totals and means for the same statements (https://www.postgresql.org/docs/current/pgstatstatements.html). A documented step-by-step before/after protocol: not found.
- **MySQL:** EXPLAIN ANALYZE output compares "optimizer's expectations" with actual execution (https://dev.mysql.com/doc/refman/8.4/en/explain.html). A before/after protocol: not found.
- Cross-engine agreement: compare the plan and the measured time on the same data before and after the change. Stated as a protocol by SQL Server (Query Store) and implied by the PostgreSQL and MySQL plan tools; no single cross-engine protocol statement was found.

## Not found or not fetched (gaps)
- PostgreSQL unused-index threshold and counter reset behaviour: not found in the fetched text.
- MySQL performance_schema per-view overhead and unused-index window: per-view pages not fetched.
- MySQL EXPLAIN ANALYZE introduction version: not found on the fetched page.
- Native date/time type guidance on all three engines: not fetched.
- MySQL OPTIMIZE TABLE and bloat behaviour: not fetched.
- SQL Server auto-update threshold numbers: on the AUTO_UPDATE_STATISTICS option page, not fetched.
