---
name: load-monitoring
description: Watch a platform load in Grafana - one dashboard of lanes, steps, stalls and restarts fed by the load jobs' own status. Use when asked to monitor, watch or dashboard a load, to bring the monitor up or down, to change what it shows, or when the agent starts or watches a load on AWS (its watcher and Stop hook). The load itself is data-operations'; this skill only reads it.
---

# Load monitoring

The dashboard answers two questions at a glance: **is the load healthy, and why
is a step not running?** Colour carries the answer; numbers back it. It reads the
`load_jobs.status_snapshot` for the selected `RUN` (reader login, process list and log files only):

```bash
uv run --no-sync python <this skill>/scripts/monitoring.py up --run <label>
uv run --no-sync python <this skill>/scripts/monitoring.py status
uv run --no-sync python <this skill>/scripts/monitoring.py stop
```

Run it from a checkout at current `origin/main`, in the repository's environment.
It starts Prometheus and Grafana in the
`edgartools-monitoring` Compose project, pushes the data source and the dashboard,
and reads them back. Do not run `docker` for this work: if the script cannot do a
step, say so and fix the script. The viewer is `http://127.0.0.1:3001/d/load-monitor`
and needs no login; the admin login is generated into a private file and never printed.

| Need | Command | It answers |
|---|---|---|
| Bring it up | `up --run <label>` | Containers healthy, exporter up, Prometheus scraping it, dashboard present. Exit 0 only when all are |
| Is it working? | `status` | The same readback; every `PROBLEM:` line says what is wrong |
| Take it down | `stop` | Stops the exporter and the containers; Grafana's and Prometheus's data stay |
| Stream meaningful updates to the agent | `stream --run <label>` | Read-only updates from this Prometheus target; emits only initial state, measured bundle changes, state transitions, and completion |

## Where the exporter runs

The load pipeline's Compose project (`infra/load-pipeline`) runs the exporter from the loader image beside the worker and
inherits its `RUN`; it needs no checkout and sees a load running in a container. `monitoring.py up` starts a host exporter
only when nothing answers on the port; pass `--run <label>` for a standalone load.

Prometheus reads one exporter at a time, named in a file on its own named volume, so no count is summed twice. A load on
AWS runs the same exporter in its Fargate task, sharing the task's processes (each step's CPU and memory show).
`infra/load-pipeline/aws-monitor.sh` opens its port to this Mac's public address only and names it to Prometheus; run it
again when no load task runs to name this Mac's exporter, and again if the Mac's address changes. Each load task has its own
public address, and Prometheus keeps the last one it was given. The watcher runs `up` and then names the target; when `up`
fails it names nothing, so the dashboard keeps scraping the previous task and shows no data for the new load. Before
reporting the dashboard as working, check that `monitoring.py status` names the running task's address (its elastic
network interface's public IP) and that the scrape target is up. The port serves counts
and step names over plain HTTP to the one address the Mac shows the internet (every machine behind the same router shares
it). The load never depends on it.

`load.sh` recreates the worker, and the exporter with it, at every start: for a minute `monitoring.py status` says the
exporter is not answering, then `load_monitor_up 1`. A host exporter served from a checkout goes blind when that
checkout is deleted (`load_monitor_up 0`): stop it, never repair it, and let the pipeline's exporter take the port.

A local container runtime that stops answering can blind the exporter and freeze
the load. Check it first with a bounded `docker version`. Report the result to
[Data Operations](../data-operations/HOSTED-LOADS.md#while-a-load-runs), which
owns runtime restart and run recovery.

The monitor shows the worker limit beside the workers running (`load_worker_budget`, `load_workers_running`): the limit is
data-operations' `worker_budget` workers, every lane together, and its `limit` label names what sets it (store, memory or vcpu).
`load_lane_occupied` uses the scheduler's lane assignments. `activity="claimed"` shows a subpipeline that holds a lane while its
load process is absent. `activity="running"` shows a subpipeline with a visible load process. Finished and failed subpipelines
do not occupy a lane.
Workers running below the limit while steps wait is a defect to explain. Whether the limit is right is read from what it yields,
never from the compute's idle CPU: report the store's rows written a minute
(`load_store_rows_per_minute` and the state file's `store <name>:` lines),
workers in use, and the database's own CPU from [Database Monitoring](../database-monitoring/SKILL.md).
Data Operations decides whether the store limit should change.

A watcher reads only its run's log. `ExecutionDoesNotExist` alone leaves status
unknown; after a confirmed runtime restart, resolve the new execution and
correlate it with the run's retained state.

## Watching an AWS load from the agent

The agent watches a load on AWS itself, from CloudWatch and the run's execution (`scripts/aws_watch.py`, read only on AWS,
no Grafana, checkout of the load or dashboard needed). Grafana and the `stream` relay below show a load; they wake nobody.

| When | Command | What it does |
|---|---|---|
| A load starts | `/usr/bin/python3 -I <this skill>/scripts/aws_watch.py install` | Adds the Stop hook to the project's `.claude/settings.local.json` (run from the project's root, with the skill linked from the main checkout) |
| Right after, in the background | `/usr/bin/python3 -I <this skill>/scripts/aws_watch.py watch <run>` | Exits on successful execution (0); terminal failure, a step given up on, unreadable AWS or an existing watcher (1); or the time bound (2, default 30 minutes, `--minutes`) |
| The load has ended | `/usr/bin/python3 -I <this skill>/scripts/aws_watch.py remove` | Takes the hook out; every other setting stays |

- **The watcher's exit wakes the agent.** Read the reason, not just the code.
  Unreadable AWS leaves status unknown; an existing watcher needs no duplicate.
  Re-arm only while the execution is confirmed running and readable. A step
  given up on need not end the whole execution.
- **The hook holds the agent to it.** When a turn ends with a load running and no watcher process on it, the turn stays open
  once with the command to run. A turn that then ends with the load still unwatched, or with AWS not readable, ends with a notice. It works in Claude Code only;
  another runtime starts the watcher the same way and has no hook.
- Watching stops when the agent's session closes or the machine sleeps; the load does not depend on either.

## The design

A step has one of seven states (the codes are never renumbered: Prometheus keeps what it stored, and a changed number repaints history; code 2 is unused), each with one of four colours that mean the same wherever a
step's state is shown (`scripts/design.py` is the only place that names them):
grey is not running (waiting, and every step once the whole load is complete), orange is running (progressing), green is finished (done), red needs a
look (failed, stalled, locked); the state's name, on hover and in the tiles, tells two of one colour apart. A change of colour is the event: nothing is
decorated, and a number is never rounded to look calm.

| Interaction | What carries it in Grafana |
|---|---|
| A step starts, works, stalls or ends | The lane board: one bar a step, coloured by state, grouped by source (the Running now table names the lane that took each running step) |
| "Show me only the steps in one state" | A click on the Done, Running, Stalled-or-locked or Failed tile keeps only those steps on the lane board, by their state at the end of the time range; the Steps list at the top picks any filter, All shows every step. A tile counts with the same states it filters (`FILTERS` in `scripts/design.py`) |
| "Why is it not running?" | The Waiting-for table: each waiting step and the step it waits for; empty means a free slot |
| A restart | An annotation on the timelines at the moment an attempt count rises, and an amber Attempt cell |
| A stall | Log age turns amber at ten minutes and red at twenty; the bar and the Stalled-or-locked tile turn red from one |
| "Why is a running step not working?" | The Why panel: the five whys of each stalled or locked step (symptom, its own database sessions, its latest statement, what it waits on, the cause or what was not measured); the Why column of Running now holds the last. |
| A failure | The Failed tile turns red from one, the bar goes red, an annotation marks the moment |
| The load ends | A green "Load complete" annotation at the `chain done` line; every lane goes grey, the tiles keep their counts |
| Database pressure | Lock waiters: amber at one, red at three (the scheduler's own limit) |
| Memory pressure | Memory free: amber under a quarter, red under a tenth (the load's own limits) |
| A rate that has gone flat | Rows written a minute per store, beside the bars |

Grafana recolours and redraws; it does not animate. A pulse, a rewind shake or
dependency lines need a custom panel plugin, which is a separate decision.

## Rules for changing it

- **Skill first, then the dashboard.** A new reading starts as a metric in
  `exporter.py` and a token in `design.py`; the panel in `dashboard.py` takes its
  colour and limits from there. No colour or threshold is typed in a panel.
- **Every panel says in its description which interaction it carries and what a
  reading means.** A test holds this.
- **The same limits as the load jobs.** Thresholds are the verdict's and the
  load's own, so the dashboard and `--status` never disagree.
- **Counts, states and times only.** Never a row value, a name from the data, an
  address or a login in a metric or a panel: the repository is public.
- **The dashboard is code.** It is pushed on every `up` and cannot be edited in
  the browser; change `dashboard.py`.
- **Nothing is mounted from a checkout.** The scrape file is inline Compose
  content; the script refuses a compose file that maps another port or binds a
  repository path.

## Not built yet

- **A step that changes state during an outage is named only in the restore summary.** The restore line counts the
  steps and bundles but does not announce a stall or restart that happened while Prometheus was unreachable. A stall
  the outage hid is not a separate line later. Close this in the relay before an agent relies on it for stalls.

- A step's projected end and the deadline rail (the load jobs script computes both in its
  log; the status does not return them yet).
- Grafana has no stall alert contact point. AWS terminal load failures and timeouts have a separate [Production Support dispatcher](../production-support/references/agent-setup.md#automatic-aws-alert-dispatch).
- Animation (see above).

## Agent progress relay

With Prometheus pointed at the local exporter or AWS task, run:

```bash
uv run --no-sync python <this skill>/scripts/monitoring.py stream --run <label>
```

The read-only relay queries Prometheus through Grafana's authenticated proxy. It verifies the run fingerprint and snapshot freshness, then emits initial counts and changes to step state, retries, grouped bundle counts, recovery, and completion. A gap means “Status unavailable,” not load failure. It forwards no rows, credentials, logs, or diagnostics.

In chat, launch it as a background job with notifications matching `^LOAD_PROGRESS ` and forward those events through `out://`; ignore poll ticks. Stopping the relay stops observation only, not the load.

The repository's loopback load chat (`apps/load-chat`) renders these same milestones in a Vercel AI SDK conversation. Follow the load's execution ARN. Step Functions confirms the load outcome independently of Prometheus; a mirror refresh that fails leaves a load complete.

**Rules the relay follows (learned from its scenario tests; change them only with a scenario):**
- One done-count change prints the summary once. Never print "N/M steps complete" both as a change and in the summary.
- A bundle is announced at a threshold of 5% of its total, and always at its final bundle. A bundle count that goes down is not announced.
- An outage is announced once; the next reading that is readable again prints a restore line, not each missed poll.
- Use `<this skill>/scripts/…` in every command. A checkout path fails the installed-bundle portability test.

**Testing the relay:** `tests/unit/test_progress_relay_scenarios.py` holds one scenario per event the relay can emit
(start variants, each step state, restarts, bundle thresholds, completion, each unavailable reason, recovery).
`tests/unit/test_progress_relay_stream.py` drives the poll loop. Run them with `pytest -q tests/unit/test_progress_relay_*.py`.
These use fabricated Prometheus replies: they prove the relay's rules, not a live load. A live check is a separate step:
start the monitor, run a load, watch `stream` against the dashboard, then stop the exporter to see the outage line.
## Handshake

Reads and shows; changes nothing of a load (its hook writes the project's local settings). Tells [data-operations](../data-operations/SKILL.md) what stalls (the runtime first, then workers against the limit), sends a lock, a slow statement or a store at its limit to [database-monitoring](../database-monitoring/SKILL.md) and an unexplained failure to [production-support](../production-support/SKILL.md). Its numbers come from data-operations' `worker_budget`; the two change together, in the loop of HOSTED-LOADS, "How a load behaves". The table of who owns what and hands off to whom is [OWNERSHIP.md](../data-platform/OWNERSHIP.md).
