# Daily load: an initialized store, changed files only

Part of the `data-operations` skill. Read this for the load of each delivery cadence on a store that has already loaded once; the first load, a reset and a new
source are [HOSTED-LOAD-ONETIME.md](HOSTED-LOAD-ONETIME.md), and the mechanics every load shares (the gate, where a load runs, how it behaves, stopping) are
in [HOSTED-LOADS.md](HOSTED-LOADS.md). The runbook for what a delivery's arrival, file changes and sizing mean is `docs/runbooks/edgar-intelligence/daily-run.md`.

## What a daily load is
Every run enumerates the whole available delivery of each source ("always load everything from source"); the Change Journal then selects only the files it
does not record as processed by the same source and target with the same file key and content hash. A day with nothing new prints `0 documents loaded` for
every subpipeline and writes nothing: that is a normal result, not a failure. Daily names the cadence; a quarterly feed does not become daily data.

## Each day
1. **Unfinished work first.** A run that stopped or failed owns its inputs, leases and pins: resume it with its own `RUN`, after the fix is merged. Never start a
   competing run over the same resources, and never take a new label to hide a failed one.
2. **The delivery is there.** Acquisition supplies the files and completion evidence. A prerequisite check of the day's subpipelines (`load.sh --prerequisites <names>`, seconds) says for each feed that delivers a folder a day whether today's (ET) is found or missing, with the latest it has. A subpipeline whose receipts are missing or unreadable stops at its first attempt, naming the file; the subpipelines that wait for it stop with it.
   A folder pattern that finds no folder adds nothing, and the check says so only when the whole subpipeline resolves to no delivery: read each subpipeline's resolved deliveries
   (`load_jobs.py --list`) against its source's `inputs.yaml`, and compare the two places captures are held ([where retained files are](SKILL.md#where-retained-files-are)).
   Replaying an old capture is not fresh data. A source whose delivery is absent or partial is deferred with its genuine dependants; independent work proceeds.
3. **Start it.** One execution of `edgartools-prod-load-run`, named `aws-<date ET>` (`-2`, `-3` for another run the same day: HOSTED-LOADS, "Where a load
   runs", has the command). It runs the gate as the first state, then every lane, the finish and the mirror's refresh. Never `force`, never a reset.
4. **Read the result.** `chain done` in the state file; each subpipeline's loaded counts. New or changed files are loaded; unchanged files cost one call each. A green load proves only the files it was
   given: where one source lists what another holds in detail (filings and their holdings), count the listed ones that have detail. A changed rule,
   policy, RDM version or other shared input reaches the files already loaded only through a forced load of the subpipelines its ticket names. Columns, keys or meaning that drifted
   hold the affected subpipeline for onboarding, refining-rules or data-quality: they are not repaired in the load.
5. **After it.** `infra/load-pipeline/aws-catalog.sh <run>` publishes each subpipeline's quality results and status to the catalog (OpenMetadata up).
6. **Failure or a stop.** On the Mac the same label resumes; on AWS a new execution carries on from what each store holds (HOSTED-LOADS, "A failure stops only what depends on it"; "Stopping loads"). A load that ends at once with no subpipeline run read a stale state
   file after a reset: that is a one-time-load matter.

## Watch an in-flight capture

1. Use one private log per source invocation. When starting a separately authorized capture, send stdout and stderr directly
   to that log so progress lines arrive as written. Resolve the log and source for a capture already underway; attach without
   restarting it. Keep the watcher separate from the capture command.
2. Use the host's Monitor tool with the filtered command below. In OMP, run it as a bounded background command with
   `notify` matching `^CAPTURE_EVENT `. Use the deadline for observation, not for the capture. Tool-call hooks do not
   observe downloads. Report the milestones in chat:
   `file_downloaded` means the file matches the publisher's byte count; `finished` means the source command
   returned successfully, not that the delivery passed receipt and hash readback.

   ```bash
   tail -n 0 -F "$capture_log" |
     awk '/^CAPTURE_EVENT .*"event": "(file_downloaded|finished|failed|cancelled)"/ { print; fflush() }'
   ```

3. At each 30-minute check, use the latest `CAPTURE_EVENT` for cumulative provider request attempts and elapsed time
   at that observation. The capture emits a count at the first attempt, no more than once a minute while making requests,
   and at each milestone. If it supplies no count, report the count as unknown. Stay silent when no evidence changes.
   Do not infer failure from silence.
4. Stop observing when the selected capture finishes, fails, is cancelled, or reaches the observation deadline.
   A lost or unreadable log leaves the outcome unknown. Stopping observation never stops the capture.

This watcher makes no vendor requests. [Load Monitoring](../load-monitoring/SKILL.md) watches the downstream load, not acquisition.

## Prove an unchanged rerun
An unchanged day's run prints `0 documents loaded` for every subpipeline; that printed result is the proof. Row counts per table are not taken
each day (over-processing: the Change Journal already shows what changed). Count rows before and after only when a Bookkeeping run shows unit rows
for a day that should be unchanged, to find why the Journal did not skip them. `--finish` rebuilds the links on purpose and is left out of this proof.
The daily-run runbook has the full procedure.
