# The finish phase never finishes: derive runs the worker out of memory, then loses its connection

Status: open
Type: bug
Owner: claude (operator, 2026-12-18: "run finish phase through 7 wastes analysis")

## Problem and root cause

The fixed image loads nothing new inside 30 minutes (load `local-20261218-noop`: subpipelines 24 minutes, lookups 3 s, links 16 s, finish 3.5 minutes), but the load never reaches `chain done`: `silver derive` ends `rc=-9` after 3 minutes in both full loads of 2026-12-18, and Docker logged an out-of-memory event for the worker container (5.85 GB) at the second one.

Measured on the Mac against the hosted store (`derive` alone in the worker, memory sampled every 5 s):

- The first derived table, `company_split`, has all 7,681 companies pending (no derive has ever finished on this store since `company_fact` was loaded: 100.5 million rows). `evaluate` reads 500 companies' facts at once and holds them as Python lists: 2.5 to 3.3 GB resident and then killed, with fewer than 200 companies built in 2.5 minutes. With 50 a batch the process stays at 0.9 to 1.0 GB, about 13 MB a company (7,675 companies in 35 minutes, about 215 a minute).
- Then the write is refused: `silver.company_split: the database refused the delivery (OperationalError)`, after the last company. `land` opens its write transaction before the evaluation starts and sends nothing to it until the rows are ready; `edgar_loader` has `idle_in_transaction_session_timeout=10min` on the hosted store, so the server ends the session 10 minutes in. The server's own message is not read yet (the server log needs the Snowflake monitor connection).
- Each derived table repeats this: a first derive on this store is hours; once one has finished, a derive builds only the partitions its change rows name.

## Checklist

- [x] A build reads at most 50 partitions' rows at once (`PARTITIONS = 50`): `test_a_build_reads_at_most_fifty_partitions_at_once` failed first (`one read held 123 partitions' rows`) and passes on PostgreSQL and MySQL with the 66 derive tests (2026-12-18 13:40 ET)
- [x] A derive's write does not sit idle in a transaction while the rows are being built: each batch of 50 partitions lands in its own short transaction and consumes its change rows (a stopped build resumes with the rest), and a full rebuild removes the partitions the reads no longer hold; `test_a_build_that_stops_keeps_the_partitions_it_landed_and_the_next_build_does_the_rest` failed first (`assert {} == {'a': Decimal('9')}`), passes with the 69 derive tests and the 53 integration tests on PostgreSQL and MySQL (2026-12-18 14:27 ET)
- [ ] Read the server's message for the refused delivery (the monitor connection) and confirm it is `idle-in-transaction timeout`
- [ ] One derive finishes on this store (hours the first time) and the next load reaches `chain done`; the finish seconds of lookups, derive and links come from `run_report.py`
- [ ] Run lookups, derive and links together instead of one after another (waiting), and report each finish step in `run_report.py`
- [ ] Learning → skill: `data-operations/HOSTED-LOADS.md` (a first derive on a store is long; the memory a batch holds), `performance-tuning/SKILL.md` (the finish steps)
