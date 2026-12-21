# Status names a started load it cannot see

Status: resolved

`load_jobs.py --status` run on the host reported "0 running" while a load started by `load.sh` was progressing inside the
pipeline's worker container (its log moving, about 8,000 MDM rows a minute): the status reads this machine's processes, and the
container's are not among them, so the started subpipeline was dropped from the count with no word.

Five whys: the count was 0 → no load process matched → the host's process table holds none of the container's → status takes
"not among the processes" as "not running" → a started, unfinished subpipeline it cannot see had no line of its own.

- [x] Failing-first test: `tests/contracts/test_status_names_a_started_load_it_cannot_see.py` failed with `KeyError: 'unseen'` before the fix, passes after (2026-12-21 18:58 ET)
- [x] Status lists a started, unfinished subpipeline with no visible load as `unseen` and prints a line saying where to read it; step states and the dashboard are unchanged (2026-12-21 18:58 ET)
- [x] Live: from the host, the running 13F Securities load is named "started and not finished, and no load of it is among this machine's processes"; inside the worker container it reads 1 running, progressing (2026-12-21 18:58 ET)
- [x] Review (Standards, Spec, GoF; `reviewer`): Spec found a start by an earlier load would be named; `unseen` reads only this load's starts, tested by `test_a_start_by_an_earlier_load_is_not_named` (2026-12-21 18:58 ET)
- [x] Learning → skill: data-operations SKILL.md, "Report a running load from its evidence": read the status where the load runs, the worker container for a `load.sh` load (2026-12-21 18:58 ET)
