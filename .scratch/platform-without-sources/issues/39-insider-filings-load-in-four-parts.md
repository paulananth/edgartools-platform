# Insider filings load in four parts

Type: task
Status: open
Owner: claude

## Question

Operator, 2026-12-22: "Nothing should take 4 hours to run". Four steps read the insider filings, and each has about 150K new ones
(counted by source, target, key and content on the hosted journal). At the load of 2026-12-17's pace on this Mac (5,929 files: people
22.7 min, silver 37, filing rows 19.6, trading symbols 6.8) they would take about 9.6, 15.6, 8.3 and 2.9 hours.

## Parts

- [x] Each step's deliveries in four parts of about the same documents (2026-12-22 18:45 ET): 24, 41, 41 and 58 folders, 164 in all, each in one
  part (`load_jobs.py --list`); `test_a_split_step_loads_every_dated_folder_once.py` holds it for every later day
- [x] Two parts may run together (2026-12-22 18:45 ET): `test_the_same_rows_delivered_by_two_deliveries_at_once_land_once` (silver) and
  `test_four_writers_creating_the_same_identifiers_at_once_leave_one_master_each` (mastering) hold it
- [x] What a bundle spent outside its own run is gone (2026-12-22 18:53 ET): each run built the whole catalog plan (4 to 6 s) and sent its check counts
  to the catalog, which the next bundle's overwrote and the finished load sends again. From the logs of 2026-12-17, a silver bundle (8
  results) lost about 100 s, an insider bundle (2) about 50 s, a symbols bundle (0) about 5 s. A run keeps its counts and
  sends nothing; its report reads its own source (0.03 s for sec.ownership). `test_load_quality_results.py`, 13 passed
- [x] Reviews (`reviewer`, three axes, both commits) answered (2026-12-22 18:54 ET): GoF leave it; Spec: every folder in one part; a rule of a shared silver
  table is not in a run's report, and no source may land one (`changed_files._tables` refuses it); one stale sentence corrected
- [x] One insider filing held in two folders counts once (2026-12-22 18:54 ET): the reader is given the filing's content and no file name, and the tables'
  primary keys are the accession number with the owner or the line (`silver-owner.yaml`, `silver-line.yaml`)
- [x] The installed package names the renamed module (2026-12-22 19:00 ET): CI failed 36 installed-package tests with "Forced include not found", since
  `packages/data-skill/pyproject.toml` still named the earlier file; `uv build` of the package now holds `quality_report.py`
- [x] Four files of a timing test leave the repository (2026-12-22 19:02 ET): #2955 committed them under `file:/`; they list 512 filings by accession number and
  folder paths of one machine, with no password, token or database address (searched by pattern). `.gitignore` names the folder, and
  `git ls-files` holds none. Cause: the test gave a `file://` address where a path was read, and `git add -A` took the folder it made
- [x] The load's image reaches the registry (2026-12-22 19:16 ET): GHCR refused a layer ("unknown blob") in at least 7 of the last 100 image builds, on this
  ticket's merge three times in a row, and the build gave up at the first refusal, so no load could start. The upload is tried up to five
  times in one job; the step run with a stand-in `docker`: two refusals end in success at the third try, endless ones fail after five
- [x] A part leaves its siblings' runs alone (2026-12-22 19:36 ET): the first batch (19:28 to 19:33 ET, eight parts, 34 runs finished) was stopped, since each
  part began a delivery by finishing every open run of the source and target, its siblings' running ones among them; one driver removed the
  files the other read ("Artifact missing or unreadable"), and parts used up their three attempts. The eight company-facts parts load the
  same way. A load finishes the open runs of its own delivery only. `test_a_load_leaves_a_run_of_another_delivery_to_that_deliverys_load`
  failed first with `sibling-1` finished, and with "Run sibling-1 ... is blocked"
- [x] The dashboard comes up with a load on this machine (2026-12-22 19:36 ET; operator, 2026-12-22: "why grafana is not up fix the skill", "add rep level hook for
  starting grafana"): the repository's hook knew an AWS start only; it takes a `load.sh` start too.
  `test_a_load_started_on_this_machine_brings_the_monitor_up` failed first with no call made
- [x] The hosted store holds this commit's merge policy and table specs (2026-12-22 19:36 ET): `rules deploy --check` said `deployed: false` while readiness passed; deployed
  and read back, 1 spec recorded and 98 unchanged. The check before a commit's first load is in data-operations, HOSTED-LOADS
- [x] The operator decides whether main's history is rewritten to drop those four files (2026-12-22 19:55 ET): the history stays as it is (operator, 2026-12-22: "leave the history alone")
- [x] The dashboard script starts from any folder (2026-12-22 19:55 ET): the hook fired at the second start (19:50 ET), and `monitoring.py` stopped with "No module named
  'bezalel'", as it does in the AWS keeper's own copy; the first test had a stand-in in the script's place. The script finds its own checkout,
  the keeper copies what it reads, and the tests start the script itself: `test_a_load_started_on_this_machine_brings_the_monitor_up` and
  `test_the_keeper_runs_its_own_copy_of_the_monitor` failed first. The hook was then run on the live dashboard
- [ ] The first deliveries timed on the hosted store: seconds a bundle with parts side by side, how many parts are admitted
  at once, and each step's total under 4 hours. Read at 2026-12-22 21:39 ET: the four mastering parts took 36 to 54 min each, 4 mastering and 4 silver parts
  ran at once, and all 8 silver and filing-row parts run now; their totals and the trading-symbol parts are still to read
- [x] Reviews of the two fixes (`reviewer`, three axes) answered (2026-12-22 19:37 ET): GoF leave it; Spec: a real run's frozen inputs name its delivery (read in 27 kept
  bundles of the stopped load), an open run of a delivery is named by every load that leaves it, and the hook logs when it gives up
- [x] A load on this machine starts the lanes its limits state (2026-12-22 20:08 ET; operator, 2026-12-22: "can we run 16 lanes"): `load.sh` counted the lanes in a
  container that saw no limits, so it said 8 whatever was set. `test_a_load_starts_the_lanes_its_limits_state` failed first with "1 lanes at
  once"; the loader image answers 16 with the limits given. The next part replaces the count and that test
- [x] The number of lanes is dynamic all through a load (2026-12-22 20:22 ET; operator, 2026-12-22: "this should must be on skill and dynamic always", "but it
  fixes the lane count at startup this must change to be dynamic and ability to scale up based on maching and capacity", "load_scale.py  must scale
  lanes also"). A load has a slot for each step it names, up to the 40 a map runs at once; a slot costs a thread. A lane opens in one when a ready
  step waits and no open lane is idle, and its step's admission reads the live memory, CPU and store, so at most one lane waits for room. The start
  script counts nothing. A stated `lanes` is a cap a running load follows. `load_scale.py` raises that cap with the workers; it reads AWS loads
  only, and a load on this Mac needs none. `test_a_load_opens_a_lane_when_a_step_waits.py`; 40 slots were held at once on a scratch emulator in 0.1 s.
  Rule in data-operations, HOSTED-LOADS, "How a load behaves"
- [x] The dashboard shows how far a running step is (2026-12-22 20:29 ET; operator, 2026-12-22: "nothing is showing as done in graffana"): the Done tile counts whole steps, and
  the bundles read were those of the one day a step is at, so they started again each day. Running now has Done %, over all the step's
  deliveries; `test_a_running_step_shows_how_far_it_is.py`. Rule in load-monitoring, "The design"
- [x] A lane reads the load jobs in under a second (2026-12-22 21:07 ET; operator, 2026-12-22: "why the delay find the root cause", "run through 7 waste analysis before
  the fix"): one read took 35 s in the worker, since each of 2,004 deliveries parsed its source's whole file again (1,818 parses of 31 files), and a
  lane reads it at its start and before each step it takes. Each file is parsed once a process, by the C parser: 0.3 s measured in the worker.
  `test_a_load_reads_each_source_file_once.py` failed first with 62 parses for 2. Seven wastes: no settings passed between callers and no change to
  how lanes open
- [x] The batch started at 20:54 ET runs with the lanes it opens itself, read against 8 lanes (2026-12-22 21:39 ET): 15 lanes, container 1.9 to 2.4 of 5.85 GB (1.2
  at 8), 6 to 7 of 8 cores (2 at 8), Mac swap close to full. A silver bundle took 0.72 to 0.90 min against 0.52 to 0.53 at 8 lanes, on 2 to 6
  bundles a part: the processor is the limit, so more lanes do not shorten a step here
- [x] An AWS load's keeper starts no exporter on this machine (2026-12-22 21:39 ET): `up` starts one only when Prometheus reads this machine's.
  `test_a_monitor_reading_an_aws_load_starts_no_exporter.py` failed first with one started for an AWS address
- [ ] The keeper brings a stopped monitor up for an AWS load: it names the target before `up`, and naming needs the running container (read in
  the code, not run)
- [x] Reviews of the dynamic lanes (`risky-reviewer`): Standards (2026-12-22 20:29 ET): six wording and test findings fixed; GoF: leave it; Spec: a forced load has one time for
  every lane, a cap shares the workers over the lanes it allows, a lane opens to record what a broken one left blocked, and a failed heartbeat fails no slot. The real worker, state machine and queue
  on a scratch emulator with 25 pretend steps: 5 lanes at work with room for 5, 12 once the room grew to 12 in the run, all 25 done
- [x] `company-facts-part-8` loaded before `finish` (2026-12-23 05:37 ET): run `local-20261222-2`, 249 documents in 35 deliveries
- [x] Two parts of one step never stop each other (2026-12-22 22:02 ET; operator, 2026-12-22: "7 wastes analysis"): `insider-filing-part-1` attempt 1 stopped with
  `silver.report_filing: another delivery changed the same rows at once`, the one such refusal in the kept logs. A delivery the database ends for a
  deadlock or a serialization failure landed nothing, and is sent again, up to five times, when its records can be read again.
  `test_a_delivery_the_database_ends_for_a_deadlock_is_delivered_again` failed first on PostgreSQL;
  `test_a_deadlocked_delivery_is_told_apart_on_every_engine.py` holds MySQL's error number, which failed first; no MySQL deadlock was run Seven wastes: no higher attempt limit and
  no reordering of writes; which step wrote the same rows is not measured
- [x] A running part gets its second worker while nothing else in this load can start (2026-12-22 22:20 ET; operator, 2026-12-22: "this is a problem 7 wastes"):
  the controller read all 144 subpipelines of the jobs file, so one outside a load of 29 named ones kept it from raising any. It reads the load's own
  queue. `test_a_load_of_named_subpipelines_raises_a_running_one_when_none_of_its_own_can_start` failed first (`assert [] == [('big', 3)]`).
  The running load was given 2 workers for each insider part by its limits; the state file shows parts 1 and 2 moved at 22:19 ET
- [x] A part is raised once (2026-12-23 00:51 ET): in run `local-20261222-2` the four ownership-symbols parts were restarted 74 times in all, one after each small
  batch, part 1 counted up to the store's 32 workers. A stated count of 2 stopped it on the running load. The test failed first with a second move
- [x] The finish fits in memory (2026-12-23 02:17 ET): `local-20261222-2` loaded all 144 subpipelines and its derived build was
  killed for memory (`oom_kill 1`); a derive worker was sized at 0.5 GB and measured 1.5 GB.
  the finish sizing test fails with 0.5 GB a worker
- [x] The finish of the load succeeds and the mirror is refreshed (2026-12-23 05:37 ET): run `local-20261222-2`, 144 subpipelines done, `chain done`,
  the derived build 106 min, mirror applied
- [ ] The links step holds less memory: it peaked at 4.2 GB on a 5.8 GB Docker machine (run `local-20261223-ncen`) and was
  killed there when the catalog containers ran beside the load, which `openmetadata-deploy` already forbids
- [x] Learning → skill, tenth batch (2026-12-23 02:17 ET): `HOSTED-LOADS.md`, a derive worker takes 1.5 GB
- [x] Learning → skill, ninth batch (2026-12-23 00:51 ET): `HOSTED-LOADS.md`, a running subpipeline is raised once
- [x] Learning → skill, eighth batch (2026-12-22 22:20 ET): `HOSTED-LOADS.md` says the idle lane is judged by the load's own subpipelines
- [x] Learning → skill, seventh batch (2026-12-22 22:02 ET): none: the writer resends its own refused delivery, held by its test
- [x] Learning → skill, sixth batch (2026-12-22 21:39 ET): load-monitoring, "Where the exporter runs": no host exporter while Prometheus reads a load on AWS
- [x] Learning → skill, fifth batch (2026-12-22 21:07 ET): none: the cause was one repeated parse, held by its test
- [x] Learning → skill, fourth batch (2026-12-22 20:29 ET): data-operations, HOSTED-LOADS, "How a load behaves" (the lanes follow the machine all through a load) and
  "Adjusting a running load" (`lanes` is a cap, `load_scale.py` raises it)
- [x] Learning → skill, third batch (2026-12-22 20:08 ET): testing, "Writing a test" 2 and "Watchers"; data-operations, `concurrent: true`; load-monitoring, "Where the
  exporter runs" (#2960). The lanes are the fourth batch's
- [x] Learning → skill, second batch (2026-12-22 19:37 ET): load-monitoring, "Where the exporter runs": the hook takes both ways a load starts; data-operations, "What it
  does, in order", 1, and HOSTED-LOADS: open work is the delivery's own, and the merge policy and specs are checked before a commit's first load
- [x] Learning → skill (2026-12-22 18:53 ET): performance-tuning, "Tune a slow step", 2: compare a run's own time with its driver's; testing, "Which tests to run": a module added, renamed or removed
