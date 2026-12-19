---
name: performance-tuning
description: Estimate how long a load, build, query or capture will take before starting it, and make a slow one faster from measurements. Use before a load of many deliveries, a long capture or a backfill, when a step is slow or grows slower as the store grows, or when asked to tune, speed up or size performance.
---

# Performance tuning

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Two jobs: say how long a thing will take **before** it starts, and make a slow thing fast **from measurements**. This
skill changes no store and no rule by itself; it hands a finding to its owner ([Hand off](#hand-off)).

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

1. **Name the claim and the number**: which step, how long now, how long is acceptable, on what store size. With no
   target number there is nothing to finish.
2. **Measure, never guess.** `scripts/dev/run_sample.py` says what limits a run (processor, disk, client or database);
   data-operations' `scripts/profile_load.py` gives each step's share and then the statement ([measure a slow
   load](../data-operations/SKILL.md#while-a-load-runs)); hosted locks, sessions and costly statements come from
   [database-monitoring](../database-monitoring/SKILL.md#reading-a-stuck-or-slow-step).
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

## Hand off

- Worker counts, bundles, windows and running the load: [data-operations](../data-operations/SKILL.md).
- A code, query, index or storage change: [mdm-engineering](../mdm-engineering/SKILL.md), with
  [sql-writer](../sql-writer/SKILL.md) for the statement.
