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
- [x] One derive finishes on this store (2026-12-18 17:24 ET; the first, on the Mac against the hosted store: 2 h 40 min, 14:28 to 17:08 ET, 67 min of CPU; `company_split` 2,789, `company_line_item` 2,200,571, `company_line_item_input` 124,038, `company_measure` 3,827,080, `company_measure_input` 8,871,538 rows; the last 10 minutes were a second delete of every change row the batches had already removed and a receipt reading every key of each table)
- [ ] The next load reaches `chain done`; the finish seconds of lookups, derive and links come from `run_report.py`
- [x] Measure where a derive's time goes (2026-12-18 17:24 ET; one batch of 50 companies, 972,426 facts, read only, on the Mac: `company_fact` fetched three times, once a build, 16.1 s and 4.3 s converting; evaluate 21.4 s, holding Python's lock, so threads cannot share it; the measure lookup 22.2 s once a derive, reading every company's master)
- [x] Redesign (operator, 2026-12-18 17:24 ET: "full redesign and implement"): the builds that share one partition are built together a batch at a time: `company_fact` read once a batch with every column a build sends, a build's derived reads read back after the build before it landed, the lookup keyed by the partition read for the batch's companies, the batch's own change rows consumed with the pending ones, no second delete, the companies dealt out to `--workers` processes, a row count instead of a key digest and a one-row probe instead of a count in the floor, one progress line a batch (2026-12-18 17:24 ET; `test_a_rebuild_reads_the_facts_once_a_batch_for_every_build` failed first with `assert 3 == 1`; 122 tests pass on PostgreSQL and MySQL)
- [x] Review (risky-reviewer, Standards, Spec and GoF) (2026-12-18 17:38 ET): fixed: a rebuild with one share builds with the engines it was given; every lookup is read each batch, after the steps before it landed. Recorded: the new tests' evidence: `..._once_a_batch_...` fails on the old code (`assert 3 == 1`); `..._dealt_out_to_workers_...` fails on the old code (no workers); `..._no_change_row_...` and `..._together_equals_...` pass on both and guard the change rows and the fused pass; the spawned path runs in `test_merge_lanes` (the shared `lanes.in_lanes`) and in the hosted proof. Accepted: a batch also removes a change row a single-table derive unit of a chain table records at the same moment; the finish runs no derive unit beside it. Left: the run-then-clear sequence is written in `run` and `rebuild` (GoF, borderline)
- [ ] Prove it on the hosted store from the same machine: a full rebuild (`silver derive --all --workers N`) gives the same row counts as the first derive, and its minutes and peak memory a worker
- [ ] The finish passes `--workers` from the memory free now and the memory a worker holds
- [ ] Run lookups, derive and links together instead of one after another (waiting), and report each finish step in `run_report.py`
- [ ] Learning → skill: `data-operations/HOSTED-LOADS.md` (a first derive on a store is long; the memory a batch holds), `performance-tuning/SKILL.md` (the finish steps)
