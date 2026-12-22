# Tune the hosted store

Status: resolved
Type: task
Owner: claude (operator, 2026-12-22: "Before that performance tune hosted store")

## What was measured (hosted store, reader login, 2026-12-22; nothing on it was changed)

- The instance is not pressed: 11 of 500 connections, 2 active, no lock wait, no session idle in a transaction.
- AutoOntology's saved queries (110 of the 114 of its last whole run timed; three were not reached in the time given and one holds
  no query): 139 s in all, the median about a third of a second. 21 take over 1.5 s and 110 s of the total.
- Twelve of the 21 were run again at once: most fall to 0.1 s, so their cost is the first read from disk. On the same warm cache,
  compiling queries off (15.1 s against 15.8 s) changed little and one process for each query was slower (21.1 s). No setting changes.
- `company_line_item` and `company_measure` are keyed by company first, and most questions ask for one line item or measure of one
  year: each reads the whole key index. The slowest question repeats that read 771 times: 22.9 KK blocks, 18.8 s.

## The two indexes

`company_line_item (line_item, currency, fiscal_year)` and `company_measure (measure, window_years, fiscal_year)`, measured on a
throwaway copy of the two tables on this Mac (a local figure), warm:

| Measured | Without | With |
|---|---|---|
| The slowest question's core, the hosted store's plan forced | 46.3 s, 17.8 KK blocks | 0.46 s, 5.6 K blocks |
| The same core, the copy's own plan | 402 ms, 24.7 K blocks | 11 ms, 5.6 K blocks |
| One line item of one year | 52 ms, 17.4 K blocks | 2 ms, 3.2 K blocks |
| One measure of one year | 145 ms, 33.3 K blocks | 2 ms, 3.7 K blocks |
| Writing the whole line item table (2.2 KK rows), two runs each | 5.8 s and 6.8 s | 10.1 s and 9.7 s |
| Writing the whole measure table (3.8 KK rows), two runs each | 12.9 s and 14.6 s | 18.4 s and 17.5 s |

The indexes take 16 MB and 27 MB. The two-column forms were 1 MB smaller each and slower on most questions.

## Findings for another owner, not built here

- **The lookup table of masters** (`mdm.mastering_lookup`) holds 9.4 GB, and its token index of 4.4 GB has never been searched.
  Since the statistics began, writing it took 12.5 K seconds, and its delete and its read of cross-references about
  3 K each. The operator ruled that every finish builds it (hosted-load-aws 29); these totals are evidence for that ticket's
  open part, not its per-load figure.
- **Reading a master's name is the most time in the slow questions' scans** (27.9 s over ten questions, counted for each repeat).
  One question names all of its 20,794 securities and then keeps ten; ranking first and naming the kept rows avoids it. Another
  needs an attribute of every company. Both belong to auto-ontology-setup 17 (business views) and the semantic views.

## Checklist

- [x] Read the store's own statistics, the saved queries' times and plans, and the design audit's index candidates (figures above) (2026-12-22 10:45 ET)
- [x] Prove the two indexes on a copy that runs the hosted store's plan, and measure their write cost (table above; the copy is removed) (2026-12-22 10:45 ET)
- [x] A silver spec declares its indexes; registering creates each one its table lacks, on a table that holds rows too, and rebuilds nothing (`tests/silver_storage/test_declared_indexes.py`: 11 failed before, "A silver table spec holds ..."; 11 pass on PostgreSQL and MySQL) (2026-12-22 10:45 ET)
- [x] The monitor reads `statements` and `tables` of every database (`tests/contracts/test_db_monitor_reads_every_database.py`: `assert [] == ['orders', 'stock']` before) (2026-12-22 10:45 ET)
- [x] An added index moves no processing identity, so no file is processed again (`tests/contracts/test_an_index_processes_no_file_again.py` failed before: the rules version held `indexes`; found by the review) (2026-12-22 10:45 ET)
- [x] The two indexes are on the hosted store, by `deploy-silver.sh`, with no load running: 2 min 13 s, two specs recorded and 97
  unchanged; both indexes read back (16 MB and 27 MB). Code without this change refuses a store whose specs declare an index, so
  every checkout or image that loads has it first (2026-12-22 10:58 ET)
- [x] The 21 slow questions timed again on the hosted store, first runs before and after: 110.3 s in all, then 68.3 s. Seven take
  less than half their time (the slowest 23.0 s, then 1.0 s; its largest read 22.9 KK blocks, then 4.7 K); at least six of the seven read through the new
  indexes. The other 14 did not move: their time is in the holdings and in the masters (findings above) (2026-12-22 10:58 ET)
- [x] Learning → skill: performance-tuning (declare an index in the spec; read a query's time honestly), database-monitoring (every database), database-administration, data-onboarding TARGETS, testing (one `adapter_test.sh` at a time) (2026-12-22 10:45 ET)
