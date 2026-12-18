# The subpipelines of one source and target run in turn

Status: resolved
Type: task
Owner: claude (operator, 2026-12-17: "option 1, fix the skills")

## Problem and root cause

Company facts load in eight subpipelines "that run in eight lanes at once", but only one ran. `ready` in `load_jobs.py` takes no
subpipeline whose source and target a running load holds, and all eight are `sec.company-facts` and `silver`. Read live: with nothing
running `ready` took `company-facts-part-1` alone, with part 1 running it took none, while the container held 3.5 GB free memory and the
CPU was low. The split test checked that every folder is in one part, never that the parts run together. The scheduler names a running
load by source and target in about twenty places (process lookup, memory, moves, status, error attribution, the Bookkeeping run), so
running subpipelines of one pair together is a scheduler change, not a setting.

## Checklist

- [x] The data-operations skill says one source and target runs one subpipeline at a time and what that means for a split; verified by reading `skills/data-operations/SKILL.md` "Load terminology" and by `ready` taking `company-facts-part-1` alone with part 1 running, in the worker, against the same text (2026-12-17 21:06 ET)
- [x] The load jobs comment and the split test's description no longer say "eight lanes at once"; verified by `grep -rn -i "lanes at once" arks/finance/rules/load-jobs.finance.yaml tests/contracts/test_company_facts_loads_in_eight_parts.py` finding nothing and `test_company_facts_loads_in_eight_parts.py` passing, 4 passed (2026-12-17 21:06 ET)
- [x] `test_the_parts_are_taken_one_after_another_because_they_share_a_source_and_target` holds the behaviour the skill states; it passes on the current scheduler (a statement of behaviour, so it did not fail first) (2026-12-17 21:06 ET)
- [x] Decision (operator, 2026-12-17: "option 1, fix the skills"): let subpipelines of one pair with disjoint inputs run together (option 1), or give each part its own target, or accept the order; the operator's word on the change
- [ ] ~~Run subpipelines of one pair together~~ deferred to the decision above: every identification by source and target (`load_pids`, `held_gb`, `load_driver`, `process_use`, `external_loads`, `errors_since`, `latest_run`) names the subpipeline too, proved on a disposable store with two parts loading at once

## Scheduler change (operator, 2026-12-17: "yes everything must be skill driven")

Design from the `gof-refactor-reviewer` consult: no class, one identity. A load is named by its `--capture-run` beside its source and
target; `ready` holds a pair only when the subpipelines do not both state `concurrent: true` or share a capture run.

- [x] Tests first: six of the seven failed (the feature was absent: `ready` took one, the process lookups had no `runs`), all pass after (2026-12-17 21:30 ET)
- [x] `ready`, `is_load_process`, `load_pids`, `held_gb`, `load_driver`, `load_workers`, `process_use`, `sampled_peak`, `errors_since`, `external_runs`, `loading` name the capture run; the 47 contract tests that import the load scripts pass (2026-12-17 21:30 ET)
- [x] The data-operations skill states the `concurrent` rule and the proof it needs (2026-12-17 21:30 ET)
- [x] Proof on a disposable store: two deliveries (`daily-20161208`, 55 files, and `daily-20170206`, 57 files; three companies in both) loaded into one store in turn and into another at once with two workers each; `company_fact` (1,613,769), `company_split` (42), `company_line_item` (34,109), `company_line_item_input` (1,894), `company_measure` (59,320) and `company_measure_input` (140,368) have the same row count and the same content hash (every column but `loaded_at`) in both (2026-12-17 22:05 ET). Limit: one pair of deliveries and three shared companies, measured on the Mac, not a repeat or a pair of the largest parts
- [x] `concurrent: true` on the eight company-facts subpipelines (`load-jobs.finance.yaml`); `test_the_parts_are_taken_together_because_each_states_concurrent_and_their_capture_runs_differ` failed before (one part taken, `['company-facts-part-1']`), passes after (2026-12-17 22:05 ET)
- [ ] ~~`run_to_publish` falls back to Bookkeeping's latest run of the source and target~~ deferred: a fallback when the logs name no run, it can name a sibling's run for a part
- [x] Review (Tessl, should fix): an outside load of the pair always holds it, since what it states is not known here; `ready` lost its `runs_busy` argument, and the test now says an outside load holds the pair whatever its run (2026-12-17 21:37 ET). The old assertion (`runs_busy` with another run admitted the part) was the defect; the new test passes on the old code once `runs_busy` is not passed, so the proof is the removed path, not a red test
- [x] Review: the skill no longer says an upsert by key commutes alone; it commutes only when no key is written by both (2026-12-17 21:37 ET)
- [ ] ~~Count each external sibling as an occupied slot (`free = slots - max(len(children), len(busy))` counts a pair once)~~ deferred: pre-existing, and an outside load of the pair now always holds it
- [ ] ~~Process discovery by `--capture-run` includes a sibling's workers when a worker's command line names no run~~ deferred: pre-existing; prove on a disposable store with two parts running, the same proof as above
- [ ] ~~Restart the running load on the new load jobs file so its eight parts run together, then read the board (Running 8, Workers running 16)~~ deferred: the running load finished all eight parts in turn (execution `aebe0e8b` succeeded, 132 of 132 done, last part 01:39 ET 2026-12-18) before the flag merged; the parts running together is proved on a disposable store only, and the next load reads the board
- [x] Reconcile the company-facts load against the retained captures: documents loaded now plus already loaded equal the capture's document files (its json files less each folder's `delivery.json`) in parts 1 to 7 (7,594; 4,247; 3,481; 3,942; 3,832; 2,992; 2,500), measured from the worker log and the capture folders (2026-12-18 06:18 ET)
- [ ] ~~Part 8 documents: 434 of 441 loaded~~ deferred to the capture owner: `daily-20180130` has no `delivery.json` and no `receipts.jsonl` (an unfinished capture, 7 documents), so the load skipped it and part 8 reports 19 of its 20 folders
- [ ] ~~The Bookkeeping run `7b32af42` (`fresh-v1-company-facts-daily-20170310`, created 18:17 ET 2026-12-17) is still `running` with no items and no deliveries~~ deferred: the shell the 18:20 ET stop left; no later run reads it; abandoning a run needs the operator's word
- [ ] ~~Silver rows read back from the hosted store~~ deferred: the reconciliation used the loader's own counts and the capture folders, not a count of stored rows, so it does not show stored rows
- [x] Learning → skill: data-operations `SKILL.md`, "Load terminology", the paragraph on one source and target (done in this change)
