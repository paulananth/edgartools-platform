# Daily load: an initialized store, changed files only

Part of the `data-operations` skill. Read this for the load of each delivery cadence on a store that has already loaded once; the first load, a reset and a new
source are [HOSTED-LOAD-ONETIME.md](HOSTED-LOAD-ONETIME.md), and the mechanics every load shares (the gate, where a load runs, how it behaves, stopping) are
in [HOSTED-LOADS.md](HOSTED-LOADS.md). The runbook for what a delivery's arrival, file changes and sizing mean is `docs/runbooks/edgar-intelligence/daily-run.md`.

## What a daily load is
Every run enumerates the whole available delivery of each source ("always load everything from source"); the Change Journal then selects only the files it
does not record as processed under the same source, file key, content hash and processing identity. A day with nothing new prints `0 documents loaded` for
every step and writes nothing: that is a normal result, not a failure. Daily names the cadence; a quarterly feed does not become daily data.

## Each day
1. **Unfinished work first.** A run that stopped or failed owns its inputs, leases and pins: resume it with its own `RUN`, after the fix is merged. Never start a
   competing run over the same resources, and never take a new label to hide a failed one.
2. **The delivery is there.** Acquisition supplies the files and completion evidence; the gate's `CAPTURES` check proves each step's receipts are readable.
   Replaying an old capture is not fresh data. A source whose delivery is absent or partial is deferred with its genuine dependants; independent work proceeds.
3. **Start it.** `infra/load-pipeline/aws-load.sh` with no `RUN`: it makes a fresh label (`aws-<date ET>`, `-2`, `-3` for another run the same day), prints it, runs the
   gate as the first state, then every lane and the finish. Never `--force`, never a reset, never a hand-picked label for a new run.
4. **Read the result.** `chain done` in the state file; each step's loaded counts. New or changed files are loaded; unchanged files cost one call each; a changed rule,
   policy, RDM version or other shared input changes the processing identity, so the files it covers load again by design. Columns, keys or meaning that drifted
   hold the affected step for onboarding, refining-rules or data-quality: they are not repaired in the load.
5. **After it.** The mirror is refreshed and each step's quality results and status are published to the catalog by `aws-load.sh` (OpenMetadata up); `aws-load.sh --catalog`
   with the run's `RUN` does the publish alone if the catalog was down.
6. **Failure or a stop.** The same label resumes (HOSTED-LOADS, "A failure stops only what depends on it"; "Stopping loads"). A load that ends at once with no step run read a stale state
   file after a reset: that is a one-time-load matter.

## Prove an unchanged rerun
Run the same load again over the same deliveries: every step prints `0 documents loaded` and no table of any store changes (count rows per table before and
after; a Bookkeeping run with unit rows means a step loaded files, so find why the Journal did not skip them). `--finish` rebuilds the links on purpose, so it is
left out of this proof. The daily-run runbook has the full procedure.
