---
name: performance-tuning
description: Estimate how long a load, build, query or capture will take before starting it, and make a slow one faster from measurements. Use before a load of many deliveries, a long capture or a backfill, when a step is slow or grows slower as the store grows, or when asked to tune, speed up or size performance.
---

# Performance tuning

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Two jobs: say how long a thing will take **before** it starts, and make a slow thing fast **from measurements**. This
skill changes no store and no rule by itself; it hands a finding to its owner ([Hand off](#hand-off)).

**A timeout is always tuned** (operator, 2026-12-26: "always apply performance tuning when there is timeout"). A query,
check, test run or step that times out is measured, fixed by [the order below](#tune-a-slow-step) and run again before
anything is reported. A longer limit is no fix, and "not measured" is no result. A count of the keys of a large table
that match nothing walks the key's index one distinct value at a time (a recursive query), then counts rows only for
the keys left; it does not scan and group the whole table.

## Estimate before starting

Before a load of many deliveries, a long capture, a backfill or a rebuild:

1. **Find the work each run repeats whatever its size**: a table rebuilt whole, a build over every master, a lookup
   read once a row. When each delivery is a run, that cost is multiplied by the deliveries and grows with the store.
   Read the target's steps and its domain skill for it, and move it to run once after the loads before loading.
2. **Time an early delivery and a late one** on a disposable store, at least one after the store holds much of what it
   will. Multiply by the delivery count, compare with the load's window and the machine's hour limit, and say the
   estimate before starting. A test that proves the files are read says nothing about how long the load takes.
3. **Know what one captured file holds before capturing a date range.** A file that is an entity's whole history as of
   now is fetched once an entity, not once for each day it filed. Estimate requests, bytes and free disk from the first
   days, and stop when they do not fit.
4. Mark every figure measured or estimated, and say where it was measured: a laptop's speed is a laptop's figure only.

## Read where a run's time went

After a load, or while one runs, read its time from its own state file, never from memory: `uv run --no-project python <this skill>/scripts/run_report.py --run <RUN label>`
(`--file <state file>` for another; `--lanes N` when the load had more lanes than it used). It prints the wall time, the lane seconds that held a subpipeline and
those that held none, each subpipeline's seconds, wait before it was taken, new and already loaded documents, deliveries and seconds a delivery, the longest
subpipeline, and the seven wastes' signals it can measure: **over-processing** (the share of subpipeline seconds that loaded no new document), **waiting** (idle lane seconds)
and **defects** (refused limits, failures, and a subpipeline that loaded documents when none were expected). Motion, transport, inventory and over-production are not in the state
file: profile one delivery (`profile_load.py`, data-operations) and read the stores and processes. A rate is a measure of one run on one machine; say so, and never carry it to another.

## Tune a slow step

**Start here whenever anything is slow or cut off**, a read-only script or a one-off query included: time each step of
it before changing a line. A failure that comes after the same number of seconds whatever was changed is a time limit
on the connection, and the step that used the time is often not the one that failed: a connection left idle in a
transaction is cut while another one works.

1. **Name the claim and the number**: which step, how long now, how long is acceptable, on what store size. With no
   target number there is nothing to finish.
2. **Measure, never guess.** `scripts/dev/run_sample.py` says what limits a run (processor, disk, client or database);
   data-operations' `scripts/profile_load.py` gives each step's share and then the statement ([measure a slow
   load](../data-operations/SKILL.md#while-a-load-runs)); hosted locks, sessions and costly statements come from
   [database-monitoring](../database-monitoring/SKILL.md#reading-a-stuck-or-slow-step). Compare each run's own time (Bookkeeping's
   start to completion) with the time its driver logs for it: the difference is work around the run, such as telling another
   service, which no step's profile shows. Work whose result the next run overwrites is done once, after the load.
3. **Take two readings at two sizes.** A time that grows with the store while the new work does not is repeated work;
   a time that grows when runs go side by side is contention.
4. **Fix in this order**, and stop when the number is met:
   - do not do it (no reader uses the result);
   - do it once (after the loads, not in each run; an input several builds read is read once for all of them, a batch at a
     time);
   - do only what changed (by key or partition);
   - do it as one set statement, not one statement a row or a lookup inside a loop;
   - give it an index, a better plan or more memory;
   - run it beside others: steps that read the same finished input and write tables of their own run together; more
     workers, then a larger machine. A worker process opens the stores its caller was given, never the configured
     ones. A step that consumes change rows removes only those it read and those its own writes recorded, by change
     id. A step chosen because its inputs hold rows counts an input an earlier step of the run fills.
5. **Change one thing, measure again** on the same data and size. Keep the change only if the number moved, and prove
   the output is the same ([the cheapest proof](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)).
6. Record before and after, with the store size, in the ticket.

## Find missing indexes and wrong column types

Each rule here is the database vendors' own, cited in the research note `.scratch/performance-tuning/research/relational-tuning-primary-sources.md`;
where they differ, it says so.

1. **Find candidates from measurement, never by guess.** Read what the store measured: its statement statistics and its
   per-table and per-index scan counts (each database has its own views; [database-monitoring](../database-monitoring/SKILL.md)
   reads them), and the queries people and AutoOntology actually ask. The database-administration skill's
   `scripts/physical_design_audit.py [--answers <probe answer files>]` reports, as the reader, each column those queries filter,
   join, group or sort on that no index or primary key leads with, how many queries use it and the slowest on the store.
2. **A suggestion is a candidate, not a change.** An engine's own index suggestion is an estimate made before the query ran
   and is never tested afterwards; check the indexes the table already holds for one that overlaps first.
3. **Every index costs every write**, and space and upkeep: add one only for a query that needs it, keep a multicolumn index
   rare, and drop one nothing uses.
4. **In a multicolumn index, the columns compared with `=` come first**: only a leading part of the key narrows the search.
5. **Index the referencing columns of a foreign key** where the database does not: some create that index with the key,
   others never do.
6. **Read a plan without side effects.** A plan with actual times runs the statement: run it for a change of data only
   inside a transaction that is rolled back, or on a disposable store.
7. **Keep the statistics current.** The optimizer plans from them; automatic upkeep is on by default, but a large load
   changes a table faster than it runs: refresh them after one.
8. **Exact values in exact types**: money and every exact figure in a decimal (`NUMBER`), never floating point, which every
   vendor calls approximate; whole numbers that may pass 32 bits in a 64-bit integer (`BIGINT`).
9. **Measure before and after on the same data**: the same queries' plans and times, and that the plan uses the new index.
   Keep the change only if the number moved ([Tune a slow step](#tune-a-slow-step)).
10. **Declare a silver table's index in its spec** (`indexes`, a list of column lists), never by hand on a store: registering
    the spec creates it on a table that holds rows, and rebuilds nothing. A candidate the key, the partition or another
    index already leads with is refused.

### Read a query's time honestly

This platform's own practice, from measuring:

- **A first run reads the disk; the next reads memory.** Compare blocks read beside seconds, and run each variant right after
  a warming run. A setting or an index that looks faster only because it ran second has changed nothing.
- **A copy proves a change only when it runs the store's plan.** Compare the copy's plan with the store's first. When they
  differ, force the store's plan on the copy (turn off the join kinds it did not use), then measure with and without the change.
- **Measure the write too**: load the whole table with and without the index, twice each in turn.
- **Read the repeats of a plan step.** A cheap step repeated many times (`loops`) is often the cost, and rows planned far below
  rows found is why it was chosen.
- **Say how many questions moved, of how many measured**, never that a store is tuned.

10. **Join a key in its own type.** A join that converts the indexed column (a fixed-length key compared with a text column)
    cannot use its index, and reads every row for each lookup. Read the plan for a conversion on the key side, and convert the
    other side once, in the view or query that joins.
11. **Time the queries a reader is graded on, alone, as the reader**, before blaming a model or a server setting: a query
    slower than the reader's statement time limit is one it can never answer.

## Server settings and caching

Change a setting only when a measurement names it, one at a time, with the same queries timed before and after. Read the cache
hit rates, the spill to disk and the memory settings first ([database-monitoring](../database-monitoring/SKILL.md)); try a
per-session setting as the reader before asking for a server one. A larger machine costs money: the operator's decision, after
the query and index fixes are measured. Add no cache or stored copy of a result until a query is still too slow once its plan is right.

The audit also reports text columns (not identifiers) whose every sampled value is a number or a date. That check is this
platform's rule, one declared shape per field ([data-profiling](../data-profiling/SKILL.md)), not a vendor's: the vendors'
date type guidance was not found. A type is changed in the table's spec by its owner. A slow answer is split first into the
model's time and the query's time: only a slow query points at an index.

## Hand off

- Worker counts, bundles, windows and running the load: [data-operations](../data-operations/SKILL.md).
- A code, query, index or storage change: [mdm-engineering](../mdm-engineering/SKILL.md), with
  [sql-writer](../sql-writer/SKILL.md) for the statement.
