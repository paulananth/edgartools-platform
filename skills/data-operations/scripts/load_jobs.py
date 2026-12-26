#!/usr/bin/env python3
"""Load captured sources into one store using subpipelines and dependencies from rules/load-jobs.yaml.

    python load_jobs.py --list               the subpipelines, in order
    python load_jobs.py --prerequisites     whether each subpipeline's delivery folders are there (today's too for a daily feed); writes nothing
    python load_jobs.py                      all the load jobs, then the derived tables, the links tables and the master binding
    python load_jobs.py --from <subpipeline>        carry on from a subpipeline (a done subpipeline costs one call: nothing is loaded twice)
    python load_jobs.py --only <subpipeline>        one subpipeline
    python load_jobs.py --lane <number>      one lane: takes ready subpipeline after ready subpipeline; run as many at once as the machine carries
    python load_jobs.py --begin              mark a load's start in the load jobs state, before its lanes start
    python load_jobs.py --finish             only what follows the loads, once every lane is done: the derived tables and the links tables
    python load_jobs.py --catalog-status     publish the catalog quality results and status of every subpipeline already done
    python load_jobs.py --clean-stopped      once no load runs: release to clean.sh the bundles stopped loads left that no unfinished run reads
    python load_jobs.py --status --run <label>  what the named load is doing: progress, rate, processes, a verdict
    python load_jobs.py --status --json --run <label>  the named load's state and the running subpipelines, stores and machine
    python load_jobs.py --auto [--slots N] [--hours H | --deadline HH:MM]
                                              watch the loads: start each ready subpipeline when a slot is free, with its workers held
                                              to --capacity, report a missed deadline and go on (see `auto`)

A running load follows the limits stated outside it (`load_limits.py`): the database's workers, a subpipeline's workers, paused
lanes and drain. It decides none of them.

Each subpipeline is the same resumable `load` command, run again until it finishes (a stopped attempt names why in its log and
the next carries on from where it stopped). The load stops at the first subpipeline that does not finish in its attempts.
STORES (default the configuration folder's hosted/, `bezalel.config_home`) is the stores folder, whose worker.env holds the logins; CAPTURES
(required: a folder, or s3://bucket/prefix, read where it is) and LOGS name the captured files and the logs; RUN names the run's state and log files, never a load's inputs (the
capture runs are the load jobs file's `capture_label`). The machine stays awake for all the load jobs
(a sleep drops a hosted connection). Run it from the checkout whose code should load.
"""
import argparse
import contextlib
import fcntl
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import functools
import fnmatch
import hashlib
import json
import os
import re
import shlex
import signal
import statistics
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))  # load_limits and capture_folders sit beside this file
import capture_coverage  # noqa: E402
import capture_folders  # noqa: E402
import capture_reads  # noqa: E402
import load_limits  # noqa: E402
from bezalel.config_home import config_home  # noqa: E402

ROOT = Path(os.environ.get("ROOT") or Path(__file__).resolve().parents[3])
# The rules the loads read: `BEZALEL_RULES_ROOT`, else the checkout's assembled install (`bezalel ark assemble`).
RULES = Path(os.environ.get("BEZALEL_RULES_ROOT") or ROOT / "install" / "rules")
HOME = Path.home()
STORES = Path(os.environ.get("STORES") or config_home(HOME) / "hosted")
CAPTURES = capture_folders.CAPTURES  # a folder, or s3://bucket/prefix; given, never assumed
LOGS = Path(os.environ.get("LOGS") or HOME / ".local/share/edgartools/load-logs")
RUN = os.environ.get("RUN", "fresh-v1")
DOCUMENTS = "LOAD_DOCUMENTS"  # set by `--documents`: the file names this load takes, comma-separated, and no other
FORCE = "LOAD_FORCE"  # set by `--force` to the load's time (UTC) for this process and the subpipelines it starts: a load is forced as a whole
def engine_command(environ: dict) -> list[str]:
    """The command that runs `bezalel`: the executable `BEZALEL` names (a checkout whose environment is
    built elsewhere), else `uv run --no-sync` in the checkout."""
    return [environ["BEZALEL"]] if environ.get("BEZALEL") else ["uv", "run", "--no-sync", "bezalel"]


ENGINE = engine_command(os.environ)


def load_env(path: Path) -> dict:
    """The shell-style `export KEY=value` lines of a private env file, parsed as data."""
    env = {}
    for line in path.read_text().splitlines():
        match = re.match(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)=(.*)$", line.strip())
        if match:
            env[match.group(1)] = shlex.split(match.group(2))[0] if match.group(2) else ""
    return env


def worker_env() -> dict:
    """The stores folder's worker.env as data, or nothing when the folder has none (CI, a fresh checkout)."""
    path = STORES / "worker.env"
    return load_env(path) if path.exists() else {}


def input_names(subpipeline: dict, held: dict) -> list[str]:
    """The inputs a subpipeline takes of the ones its source holds: those its `input` names (a name, or a list), else every one."""
    wanted = subpipeline.get("input", list(held))
    return [wanted] if isinstance(wanted, str) else wanted


@functools.cache
def parsed(text: str):
    """What a source's YAML file states, parsed once a process by the C parser where PyYAML has it: a load has thousands of
    deliveries, each reading its source's files, and every lane reads them before it takes work. Read it, never change it."""
    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def resolve_input(subpipeline: dict, sources: Path) -> dict:
    """The subpipeline with its `deliveries`, read from its source's `inputs.yaml`, which holds the inputs by name: the ones the subpipeline
    names with `input` (a name, or a list of names), else every one, in that order. An input is one folder (`folder`), or every
    complete folder a pattern names (`folders`, see `found`). A subpipeline is named after what it loads, never after a file. Each
    delivery has its own capture run: the subpipeline's, then the delivery's name (or its `capture_name`; empty for a delivery loaded
    under the subpipeline's alone), so a delivery added to the file, or a folder found beside the others, renames no earlier one's.
    The `facts` and `revision` that belong to one file are its delivery's."""
    if "source" not in subpipeline:
        return subpipeline
    path = sources / subpipeline["source"] / "inputs.yaml"
    held = {}
    if path.exists():
        held = (parsed(path.read_text()) or {}).get("inputs") or {}
    if not held:
        raise ValueError(f"{subpipeline['name']}: names no input, and {subpipeline['source']} holds none")
    names = input_names(subpipeline, held)
    if not isinstance(names, list) or not names or not all(isinstance(name, str) for name in names):
        raise ValueError(f"{subpipeline['name']}: input is a name or a list of names, not {names!r}")
    for name in names:
        if name not in held:
            raise ValueError(f"{subpipeline['name']}: {subpipeline['source']} has no input {name!r} (it holds {sorted(held)})")
    if "revision" in subpipeline:
        raise ValueError(f"{subpipeline['name']}: a revision belongs to one file: state it on the delivery in {subpipeline['source']}/inputs.yaml")
    deliveries, dated = [], dated_by_file(subpipeline, sources)
    for name in names:
        if "root" in held[name]:
            raise ValueError(f"{subpipeline['name']}: input {name!r} states a root: every input is a folder under the captures folder")
        for called, entry in held_deliveries(subpipeline, name, held[name], dated):
            folder = entry.get("folder")
            if not isinstance(folder, str) or not folder or folder.startswith("/") or ".." in Path(folder).parts:
                raise ValueError(f"{subpipeline['name']}: input {name!r} needs a folder under the captures folder, not {folder!r}")
            called_as = entry.get("capture_name", called)
            run = subpipeline["capture_run"] + (f"-{called_as}" if called_as else "")
            deliveries.append({"delivery": called, "capture": folder, "capture_run": run, "minutes": subpipeline["minutes"],
                               "facts": {**(subpipeline.get("facts") or {}), **taken(entry.get("facts") or {}, subpipeline, sources)},
                               **({"revision": entry["revision"]} if "revision" in entry else {})})
    # The subpipeline may take its minutes once a delivery: its bound is all of them, each load's is the file's.
    return {**subpipeline, "deliveries": deliveries, "minutes": subpipeline["minutes"] * len(deliveries)}


def captures() -> str:
    """The captures place the load was given; a load with none stops before it reads anything."""
    if not CAPTURES:
        raise SystemExit("CAPTURES is not set: name the captures place, a folder or s3://bucket/prefix")
    return str(CAPTURES)


def dated_by_file(subpipeline: dict, sources: Path) -> bool:
    """Whether the subpipeline's target reads a delivery's date from its file name (`delivered`), so a folder needs no `delivery.json`."""
    path = sources / subpipeline["source"] / "source.yaml"
    targets = (parsed(path.read_text()).get("bookkeeping") or {}).get("targets") or {} if path.exists() else {}
    return "delivered" in (targets.get(subpipeline.get("target")) or {})


def held_deliveries(subpipeline: dict, name: str, entry: dict, dated: bool = False) -> list[tuple[str, dict]]:
    """An input's deliveries, by name: the input itself, or one a folder its pattern finds, named after that folder, with the
    facts and revision the folder states over the input's facts; the input's `revision` is a floor under each folder's own, raised when a rule change makes a delivery's records differ from what the store holds. `newest: true` takes the last folder by name alone, for
    folders that each replace the one before; `except` names folders a load leaves out (a captured folder is never edited, so a folder that
    holds a defect is left out by name). `day_ranks_from: <revision>` is for a source of filings: see `ranked`."""
    if "folders" not in entry:
        return [(name, entry)]
    if {"folder", "capture_name"} & set(entry):
        raise ValueError(f"{subpipeline['name']}: input {name!r} names its folders by a pattern: a folder and a capture "
                         "name belong to one folder")
    floor, from_here = entry.get("revision"), entry.get("day_ranks_from")
    held = found(captures(), entry["folders"])
    for folder, stated in held:
        if not stated and (not dated or any(other for _, other in held)):  # an unranked folder would rank below every stated one
            raise ValueError(f"{folder} holds receipts and no delivery.json that states its delivery")
    return [(PurePosixPath(folder).name, {"folder": folder, "facts": {**(entry.get("facts") or {}), **stated.get("facts", {})},
                                          **({"revision": ranked(PurePosixPath(folder).name, stated.get("revision", floor), floor or 0, from_here)}
                                             if "revision" in stated or floor is not None else {})})
            for folder, stated in held[-1 if entry.get("newest") else 0:]
            if PurePosixPath(folder).name not in entry.get("except", ())]


def ranked(name: str, stated: int, floor: int, day_ranks_from: int | None) -> int:
    """A delivery's revision: what its capture states, or the floor above it. A folder that states `day_ranks_from` or later ranks by the
    day in its name instead, then by its number: a filing is as old as its day, so an older day captured late stays below a newer one,
    and two captures that start in one second share no rank. The floor is for the ranks captures state: after a rule change a load of these
    days is refused as contradictory, and a forced load publishes them again."""
    if day_ranks_from is None or stated < day_ranks_from:
        return max(stated, floor)
    day = re.fullmatch(r"daily-(\d{8})(?:-(\d+))?", name)
    if not day:
        raise ValueError(f"{name} names no day to rank by (daily-<yyyymmdd>)")
    return capture_folders.revision(datetime.strptime(day[1], "%Y%m%d").replace(tzinfo=timezone.utc), int(day[2] or 1) - 1)


@functools.cache
def found(captures: str, pattern: str) -> tuple[tuple[str, dict], ...]:
    """Each complete folder under the captures folder that a pattern (a glob on the folder's last part) names, in name order,
    with what its `delivery.json` states, {} without one. Listed once a process: every attempt of a subpipeline resolves the load jobs again, and
    the deliveries a process loads are the ones it found when it started."""
    held = tuple((folder, capture_folders.delivery(captures, folder)) for folder in capture_folders.complete(captures, pattern))
    return held


def taken(facts: dict, subpipeline: dict, sources: Path) -> dict:
    """The facts of a file that the subpipeline's target declares (`run: {facts: [...]}`): two targets of one file take different ones."""
    if not facts:
        return {}
    targets = (parsed((sources / subpipeline["source"] / "source.yaml").read_text()).get("bookkeeping") or {}).get("targets") or {}
    declared = ((targets.get(subpipeline["target"]) or {}).get("run") or {}).get("facts") or []
    return {name: value for name, value in facts.items() if name in declared}


def loads(subpipeline: dict) -> list[dict]:
    """One load a delivery, in order: the subpipeline as `arguments` takes it, with the delivery's folder, capture run and position.
    When documents are named (`DOCUMENTS`), only the deliveries that hold them (`holding`)."""
    found = [{**subpipeline, **delivery} for delivery in subpipeline["deliveries"]]
    named = [name for name in os.environ.get(DOCUMENTS, "").split(",") if name]
    return holding(subpipeline["name"], found, named) if named else found


def holding(name: str, found: list[dict], documents: list[str]) -> list[dict]:
    """The loads that hold the named documents, each document from the last delivery whose receipts list it, with the names it
    takes there. The receipts are read from the last delivery back, only until every name is found. A name none lists stops."""
    wanted, taken_from = set(documents), {}
    for at in reversed(range(len(found))):
        if not wanted:
            break
        held = capture_folders.listed(captures(), found[at]["capture"])
        here = sorted(one for one in wanted if one in held)
        if here:
            taken_from[at], wanted = here, wanted - set(here)
    if wanted:
        raise ValueError(f"{name}: no captured folder lists {', '.join(sorted(wanted))}")
    return [{**found[at], "documents": taken_from[at]} for at in sorted(taken_from)]


def jobs_file(path: Path = RULES / "load-jobs.yaml") -> dict:
    """The load jobs file read with each ark's part beside it."""
    from bezalel.rules import files

    return files.combined(path)


def defined(chain: dict) -> list[dict]:
    """The subpipelines as the load jobs file states them: names and waits, with no input resolved and no capture storage read."""
    return chain["subpipelines"] if "subpipelines" in chain else chain["steps"]


def load_jobs(path: Path = RULES / "load-jobs.yaml", sources: Path = RULES.parent / "sources") -> list[dict]:
    """The configured subpipelines with the file's defaults and each one's resolved deliveries."""
    chain = jobs_file(path)
    defaults = chain.get("defaults") or {}
    subpipelines = [resolve_input({**defaults, "capture_run": f"{chain['capture_label']}-{definition['name']}", **definition}, sources)
                    for definition in defined(chain)]
    # A forced load's revision ends with a place: one a bundle, numbered in the order the deliveries rank unforced, not the order they are
    # listed in, so an older period never stands over a newer one. One that states no rank is below every one that does.
    every = [(subpipeline, one) for subpipeline in subpipelines for one in subpipeline.get("deliveries", ())]
    ordered = sorted(every, key=lambda held: held[1].get("revision") or 0)
    counts = [1] * len(ordered)
    if os.environ.get(FORCE):  # many deliveries, each a read of its receipts: read side by side
        for source in {subpipeline["source"] for subpipeline, _ in ordered}:
            reading_of(source)  # once, before the readers would each read it
        with ThreadPoolExecutor(capture_folders.READERS) as readers:
            counts = list(readers.map(lambda held: bundle_count(held[0]["source"], held[0]["target"], capture_of(held[1])), ordered))
    place = 0
    for (_, delivery), count in zip(ordered, counts, strict=True):
        delivery["position"] = place
        place += count
    for subpipeline in subpipelines:
        priority = subpipeline.get("priority", 3)
        if type(priority) is not int or priority not in (1, 2, 3):  # `true` and `2.0` are not tiers
            raise ValueError(f"{subpipeline['name']}: priority must be 1, 2 or 3, not {priority!r}")
        if type(subpipeline.get("one_document", False)) is not bool:  # `1` and `0.0` compare equal to a boolean
            raise ValueError(f"{subpipeline['name']}: one_document is true or false, not {subpipeline['one_document']!r}")
        peak = subpipeline.get("peak_gb")
        if peak is not None and (type(peak) not in (int, float) or peak <= 0):
            raise ValueError(f"{subpipeline['name']}: peak_gb is a positive number of gigabytes, not {peak!r}")
        measured = subpipeline.get("worker_gb")
        if measured is not None and not (isinstance(measured, (int, float)) and 0.01 <= measured <= 64):
            raise ValueError(f"{subpipeline['name']}: worker_gb must be a number from 0.01 to 64 gigabytes, not {measured!r}")
        most = subpipeline.get("max_workers")
        if most is not None and (type(most) is not int or most < 1):
            raise ValueError(f"{subpipeline['name']}: max_workers is a whole number of workers from 1, not {most!r}")
    return subpipelines


def needs(subpipelines: list[dict]) -> dict[str, set[str]]:
    """What each subpipeline follows: every subpipeline it waits for, and nothing else."""
    return {subpipeline["name"]: set(subpipeline.get("waits_for") or []) for subpipeline in subpipelines}


def blocked(subpipelines: list[dict], failed: set[str]) -> set[str]:
    """Every subpipeline that follows a failed subpipeline through its waits, however far."""
    follows, stuck = needs(subpipelines), set()
    while True:
        more = {name for name, before in follows.items() if name not in stuck and (before & (failed | stuck))}
        if not more:
            return stuck
        stuck |= more


def chain_length(subpipelines: list[dict], minutes: dict[str, float] | None = None) -> dict[str, float]:
    """Each subpipeline's time plus the longest chain of subpipelines that must follow it: its measured or estimated minutes when
    given, else its `minutes` (a bound on one attempt, so only a proxy). Starting the long chains first is its use."""
    after: dict[str, list[str]] = {subpipeline["name"]: [] for subpipeline in subpipelines}
    for name, before in needs(subpipelines).items():
        for earlier in before:
            after[earlier].append(name)
    minutes, memo, walking = minutes or {s["name"]: s["minutes"] for s in subpipelines}, {}, set()

    def total(name: str) -> int:
        if name in walking:  # a cycle of waits: counted once, and `auto` stops on it
            return 0
        if name not in memo:
            walking.add(name)
            memo[name] = minutes[name] + max((total(later) for later in after[name]), default=0)
            walking.discard(name)
        return memo[name]

    return {name: total(name) for name in minutes}


def measured(text: str) -> dict[str, float]:
    """Each done subpipeline's minutes, from its first `attempt 1 start` to its `done:` line in the run's state file."""
    start, took = {}, {}
    for found in re.finditer(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ET (\S+) (attempt \d+ start|done:)", text, re.M):
        when = datetime.strptime(found.group(1), "%m-%d %H:%M:%S")
        name = found.group(2)
        if found.group(3).startswith("attempt"):
            start.setdefault(name, when)
        elif name in start and name not in took:
            took[name] = (when - start[name]).total_seconds() / 60 % 1440
    return took


def minutes_running(text: str, names: set[str], now: datetime) -> dict[str, float]:
    """Minutes since each named subpipeline's first `attempt 1 start` in the state file. The file outlives a scheduler, so a restart
    does not reset what a running subpipeline has used (a restarted scheduler once counted a 94-minute subpipeline as new and projected
    its end 3 hours too early)."""
    first = {}
    for found in re.finditer(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ET (\S+) attempt 1 start", text, re.M):
        first.setdefault(found.group(2), datetime.strptime(found.group(1), "%m-%d %H:%M:%S").replace(year=now.year))
    clock_now = now.replace(tzinfo=None)
    return {n: (clock_now - first[n]).total_seconds() / 60 for n in names if n in first}


def estimates(subpipelines: list[dict], took: dict[str, float]) -> dict[str, float]:
    """Each subpipeline's minutes: what it took when done, else its bound times the median share of its bound the done subpipelines
    used (the bound itself while nothing has run). An estimate, labelled so wherever it is shown."""
    ratios = [took[s["name"]] / s["minutes"] for s in subpipelines if s["name"] in took and s["minutes"]]
    share = statistics.median(ratios) if ratios else 1.0
    return {s["name"]: took.get(s["name"], s["minutes"] * share) for s in subpipelines}


def remaining(subpipelines: list[dict], done: set[str], running: dict[str, float], estimate: dict[str, float]) -> float:
    """The minutes left on the longest chain of subpipelines not yet done. A running subpipeline counts what it has not yet used of its
    estimate (`running` gives each one's minutes so far); one that has outrun its estimate has disproved it, so its
    bound is all that is left to count and the figure is then an upper bound."""
    def left(subpipeline: dict) -> float:
        name, used = subpipeline["name"], running.get(subpipeline["name"], 0.0)
        return max((estimate[name] if used < estimate[name] else subpipeline["minutes"]) - used, 0.0)

    cost = {s["name"]: 0.0 if s["name"] in done else left(s) for s in subpipelines}
    return max(chain_length(subpipelines, cost).values(), default=0.0)


def runs_of(subpipeline: dict) -> set[str]:
    """The capture runs a subpipeline loads, one for each of its deliveries: what names its load beside its source and target."""
    return {delivery["capture_run"] for delivery in subpipeline.get("deliveries", ())}


def alongside(one: dict, other: dict) -> bool:
    """Whether two subpipelines of one source and target may run together: each states `concurrent: true` (its outputs do not depend on
    the order of the other's) and they load different capture runs, so no delivery is written by both."""
    return bool(one.get("concurrent") and other.get("concurrent")) and runs_of(one).isdisjoint(runs_of(other))


def ready(subpipelines: list[dict], done: set[str], running: set[str], failed: set[str], free: int,
          busy: frozenset | set = frozenset(), estimate: dict[str, float] | None = None,
          among: set[str] | None = None) -> list[str]:
    """The subpipelines to start now: each follows only done subpipelines, is not blocked by a failure, and does not share its source
    and target with a load already running (two loads of one pair write the same outputs), unless both state `concurrent: true` and
    their capture runs are disjoint (`alongside`). A load running outside this one (`busy`) always holds its pair: what it states is not
    known here. The load jobs file's `priority` first
    (1 before 2 before 3), then the longest chain (see `chain_length`); at most `free`. With `among` (the subpipelines a load may
    take), only those are chosen, so one outside the load never holds its source and target from one inside it."""
    follows, stuck = needs(subpipelines), blocked(subpipelines, failed)
    length = chain_length(subpipelines, estimate)
    held = [s for s in subpipelines if s["name"] in running]
    chosen: list[dict] = []
    for subpipeline in sorted(subpipelines, key=lambda s: (s.get("priority", 3), -length[s["name"]])):
        pair = (subpipeline["source"], subpipeline["target"])
        outside = pair in busy
        if (subpipeline["name"] in done or subpipeline["name"] in running or subpipeline["name"] in failed or subpipeline["name"] in stuck
                or (among is not None and subpipeline["name"] not in among)
                or not follows[subpipeline["name"]] <= done or outside or len(chosen) >= free
                or any(not alongside(other, subpipeline) for other in held + chosen if (other["source"], other["target"]) == pair)):
            continue
        chosen.append(subpipeline)
    return [subpipeline["name"] for subpipeline in chosen]


def swap_fraction(text: str) -> float | None:
    """The share of swap in use, from `sysctl vm.swapusage` (macOS); None when it cannot be read."""
    found = re.search(r"total = ([\d.]+)M\s+used = ([\d.]+)M", text)
    return float(found.group(2)) / float(found.group(1)) if found and float(found.group(1)) else None


BOUNDARY_MINUTES = 1.0  # a subpipeline is moved this soon after one of its bundles completes, so next to nothing is abandoned
WORKER_GB = 0.5  # the memory a worker is sized for
DERIVE_WORKER_GB = 1.5  # a derive worker evaluates whole companies in its own process: measured, the largest used 1.5 GB
PEAK_SAMPLE_SECONDS = 10  # how often a running subpipeline's memory is read for the peak its done or stopped line names
WORKERS_PER_VCPU = 4  # a worker waits on the database much of the time, so a vCPU carries several


def workers_range(vcpu: float, memory_gb: float, worker_gb: float = WORKER_GB) -> tuple[int, int]:
    """The workers a task can carry, from what it has: its memory in worker-sized shares (`worker_gb`, half a gigabyte
    unless a subpipeline has been measured smaller), at most four to a vCPU, never fewer than one. The range follows the compute
    (a 1 vCPU, 4 GB task carries up to 4; 2 vCPU, 8 GB up to 8), so it is the configuration's, never a fixed two to eight."""
    return 1, max(1, min(int(memory_gb / worker_gb + 1e-9), int(vcpu * WORKERS_PER_VCPU)))


CGROUP = Path("/sys/fs/cgroup")
GATE_SETTLE_SECONDS = 5  # an admitted subpipeline's quota is reserved this long, until the live memory reading shows it
GATE_POLL_SECONDS = 1


def free_gb(root: Path = CGROUP, meminfo: Path = Path("/proc/meminfo")) -> float | None:
    """The memory this container has free now: its cgroup limit less its use (the file cache counted free), or, where the cgroup
    has no limit (a container on a Docker VM, whose memory is the VM's), the memory the machine reports available; None where
    neither can be read."""
    try:
        limit = (root / "memory.max").read_text().strip()
        if limit != "max":
            cache = next((int(line.split()[1]) for line in (root / "memory.stat").read_text().splitlines()
                          if line.startswith("inactive_file ")), 0)
            return (int(limit) - int((root / "memory.current").read_text()) + cache) / 2**30
    except (OSError, ValueError):
        pass
    try:
        return next(int(line.split()[1]) for line in meminfo.read_text().splitlines() if line.startswith("MemAvailable:")) / 2**20
    except (OSError, ValueError, StopIteration):
        return None


def free_share(root: Path = CGROUP, meminfo: Path = Path("/proc/meminfo")) -> float | None:
    """The share of memory free: `free_gb` over the cgroup limit, or over the machine's total where the cgroup has none;
    None where either cannot be read."""
    free = free_gb(root, meminfo)
    try:
        limit = (root / "memory.max").read_text().strip()
        total = int(limit) / 2**30 if limit != "max" else None
    except (OSError, ValueError):
        total = None
    if total is None:
        try:
            total = next(int(line.split()[1]) for line in meminfo.read_text().splitlines() if line.startswith("MemTotal:")) / 2**20
        except (OSError, ValueError, StopIteration):
            return None
    return free / total if free is not None and total else None


def load_running() -> bool:
    return bool(external_loads())


def cpu_level() -> str:
    """The machine's CPU pressure now, as admission reads it: `high` above one and a half times the cores in load average."""
    return pressure(os.getloadavg()[0], os.cpu_count() or 1, None)


def reservations_path(gate: Path) -> Path:
    return gate.with_name(gate.name + ".reserved")


def reserved_gb(gate: Path) -> float:
    """The gigabytes admitted subpipelines hold while their quota has not yet shown in the memory reading. Read by the caller holding the gate."""
    return sum(item["gb"] for item in active_reservations(gate))


def active_reservations(gate: Path) -> list[dict]:
    path, now = reservations_path(gate), time.time()
    try:
        items = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    return [item for item in items if item["until"] > now]


def reserve(gate: Path, gb: float, hold: float) -> None:
    """Hold `gb` for `hold` seconds, after which the live memory reading shows it. Called by the caller holding the gate."""
    path = reservations_path(gate)
    items = active_reservations(gate) + [{"gb": gb, "until": time.time() + hold}]
    spare = path.with_name(path.name + ".new")
    spare.write_text(json.dumps(items))
    spare.replace(path)


def admit(want: int, worker_gb: float, lock: Path, free=free_gb, running=load_running, pressed=lambda: cpu_level() == "high",
          sleep=time.sleep, settle: int = GATE_SETTLE_SECONDS, poll: int = GATE_POLL_SECONDS, say=lambda text: None,
          one_document: bool = False, peak_gb: float = 0.0, reserved=lambda: 0.0, store=lambda: None, held_back=lambda: False,
          base: int | None = None, had: int | None = None, urgent: bool = False, ahead=lambda: False, wait: bool = True) -> int:
    """The workers a subpipeline starts with: its own `want` when the memory is there, fewer when it is not (at least half of them;
    all of them for a subpipeline of one document, which the controller never moves), and none until the memory of that floor is free and the CPU is not pressed, unless no other load runs, when waiting would never end. One subpipeline is
    admitted at a time: the lock is held through the settle window, so the next one reads the memory this one takes; a subpipeline
    that waits holds it only while it reads, so a subpipeline that fits is admitted meanwhile. A
    container whose memory cannot be read gives the subpipeline its own workers. One load runs in one container. The floor's memory is
    at least the subpipeline's measured `peak_gb`, and the free memory read leaves out what the running subpipelines have yet to reach of
    theirs (`reserved`, `unreached_peaks`): a subpipeline still growing to its peak is not free memory. The store bounds it too
    (`store`, the workers it can still take, `store_left`): a subpipeline waits until the store carries its floor, and starts with
    no more than the store has left. A subpipeline of one document waits for one free store worker only, not all of its own: it
    starts with all of them, past the store's limit. A wait ends with 0 workers when the subpipeline is `held_back` (its lane is
    paused, or the load drains). With a `base`, the floor is half of the smaller of it and `want`: a stated count waits for no
    more than the subpipeline's own workers ask. With `had`, the workers a moved subpipeline's load ran with, it is a restart: it never
    waits, since it takes back what it gave up, and starts with `want`, a raise held to what the store has left. An `urgent`
    subpipeline (priority 1) that waits for the store holds `<gate>.urgent` shared, and a subpipeline that is not urgent waits while `ahead`
    says one does, so the store's workers go to the urgent subpipeline first. With `wait=False` it never waits: 0 when the gate is
    held or the subpipeline cannot start now."""
    floor = want if one_document else max(1, min(want, base or want) // 2)
    store_floor = 1 if one_document else floor
    waited, waiting, marked = False, None, None  # a waiter holds `<gate>.wait` shared, so the controller raises nothing meanwhile
    try:
        while True:  # the lock is held for a reading and an admission only: a subpipeline that waits lets the others be admitted
            handle = lock.open("a")
            try:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:  # another subpipeline's settle window holds the gate: not now
                    handle.close()
                    return 0
                if held_back():
                    handle.close()
                    return 0
                room, held = free(), 0.0
                if room is not None:
                    held = reserved() + reserved_gb(lock)
                    room -= held
                need = max(floor * worker_gb, peak_gb)
                left = store()
                full = left is not None and left < store_floor
                short = room is not None and room < need
                busy = not short and not full and pressed()
                yields = not urgent and ahead()
                if had is not None or not (short or full or busy or yields) or not running():
                    break  # admitted: the gate stays held through the settle window
                if not wait:  # a lane checks before it takes: a subpipeline that cannot run now is not taken
                    handle.close()
                    return 0
                if waiting is None:  # marked before the gate is let go, so the controller never sees a moment with neither held
                    waiting = wait_path(lock).open("a")
                    fcntl.flock(waiting, fcntl.LOCK_SH)
                if urgent and full and marked is None:
                    marked = urgent_path(lock).open("a")
                    fcntl.flock(marked, fcntl.LOCK_SH)
            except BaseException:
                handle.close()
                raise
            handle.close()
            if not waited:
                say(f"waits for {need:.1f} GB of free memory ({room:.1f} GB now"
                    + (f", {held:.2f} GB more held for running subpipelines' peaks)" if held else ")") if short else
                    f"waits for the store: it takes {max(left, 0)} more workers, {store_floor} needed" if full else
                    "waits for an urgent subpipeline on the store" if yields else
                    "waits for the CPU (the machine is pressed)")
                waited = True
            sleep(poll)
    finally:
        if waiting is not None:
            waiting.close()
        if marked is not None:
            marked.close()
    if had is not None:  # the controller weighed the memory when it asked for the move
        granted = want if left is None else max(min(want, had), min(want, left))
    else:
        granted = want if room is None else max(floor, min(want, int(room / worker_gb + 1e-9)))
        granted = granted if left is None else max(floor, min(granted, left))
    reserve(lock, max(granted * worker_gb, peak_gb), settle)  # the quota is held while the gate is let go
    handle.close()  # closing the file releases the lock: the next subpipeline reads the reservation, not a settle window
    return granted


STORE = "LOAD_STORE"  # the name of the database the load writes to, a `stores:` entry of the load jobs file


def store_workers(path: Path = RULES / "load-jobs.yaml", name: str | None = None) -> int | None:
    """The workers the named store carries at once across every running subpipeline (`LOAD_STORE` unless named): the limit stated for
    the running load (`load_limits`), else four to a core within half its memory in work_mem shares. None when the load
    names no store."""
    name = name if name is not None else os.environ.get(STORE)
    if not name:
        return None
    stores = jobs_file(path).get("stores") or {}
    if name not in stores:
        raise SystemExit(f"No store named {name}: {', '.join(sorted(stores)) or 'the load jobs file names none'}")
    store = stores[name]
    if stated := load_limits.applied(LOGS / f"chain-{RUN}.log").get("store_workers"):
        return stated
    return rule_workers(store)


def rule_workers(store: dict) -> int:
    """The workers a `stores:` entry carries by rule: four to a core, within half its memory in work_mem shares."""
    return max(1, min(int(store["vcpu"] * WORKERS_PER_VCPU), int(store["memory_gb"] / 2 / store["work_mem_gb"] + 1e-9)))


def workers_in_use(listing: str, charges: dict[tuple[str, str], int] | None = None) -> int:
    """The store workers every load running here holds: the sessions it was measured to open (`charges`, by source and target,
    `session_charges`), else its driver's `--workers` (a `--prerequisites` loads nothing), once a source and target: a load started
    through a launcher (`uv run`) shows twice, the launcher and the driver."""
    loads = {}
    for line in listing.splitlines():
        found, which = re.search(r"--workers (\d+)", line), re.search(r"--source (\S+) --target (\S+)", line)
        if LOAD_COMMAND.search(line) and found and which and not re.search(r" --prerequisites( |$)", line):
            loads[which.groups()] = max(loads.get(which.groups(), 0), int(found.group(1)))
    charges = charges or {}
    return sum(charges.get(load, declared) for load, declared in loads.items())


def priority_extra(carried: int, path: Path = RULES / "load-jobs.yaml") -> int:
    """The workers past `carried` a priority 1 subpipeline may take: the loaded store's `priority_extra_percent` of it, 0 unsaid."""
    store = (jobs_file(path).get("stores") or {}).get(os.environ.get(STORE)) or {}
    return carried * int(store.get("priority_extra_percent", 0)) // 100


def store_left(listing: str | None = None, charges: dict[tuple[str, str], int] | None = None,
               urgent: bool = False) -> int | None:
    """The workers the store can still take (below zero when the running subpipelines hold more); None with no store declared. An
    `urgent` (priority 1) subpipeline also has the store's `priority_extra`."""
    carried_by_store = store_workers()
    if carried_by_store is None:
        return None
    if urgent:
        carried_by_store += priority_extra(carried_by_store)
    return carried_by_store - workers_in_use(process_listing() if listing is None else listing, charges)


def sessions_path(state: Path) -> Path:
    return state.with_name(state.name + ".sessions")


def record_sessions(state: Path, since: dict[str, datetime], seen: dict[str, int]) -> None:
    """Keep each running subpipeline's most sessions at work (active or in a transaction) in its current start (`since`: its last
    attempt or move), one reading a cycle, beside the state file. Its one writer is the controller, or the local scheduler
    (`auto`) where that runs the load instead."""
    path = sessions_path(state)
    try:
        kept = json.loads(path.read_text())
    except (OSError, ValueError):
        kept = {}
    fresh = {}
    for name, started in since.items():
        mark, before = started.isoformat(), kept.get(name) or {}
        same = before.get("since") == mark
        fresh[name] = {"since": mark, "peak": max(before.get("peak", 0) if same else 0, seen.get(name, 0)),
                       "readings": (before.get("readings", 0) if same else 0) + 1}
    spare = path.with_name(path.name + ".new")
    spare.write_text(json.dumps(fresh))
    spare.replace(path)


def measure_store(state: Path, reader_url: str | None, since: dict[str, datetime]) -> None:
    """Read the running subpipelines' sessions at work and keep each one's peak; a reading that fails keeps nothing, so the peaks kept
    stand and count no further reading."""
    seen = subpipeline_sessions(reader_url) if reader_url and since else None
    if seen is not None:
        record_sessions(state, since, {name: one["active"] + one["idle_in_transaction"] for name, one in seen.items()})


def session_charges(state: Path, subpipelines: list[dict], since: dict[str, datetime], readings: int = 2) -> dict[tuple[str, str], int]:
    """The store workers each running subpipeline is measured to hold, by its source and target: its peak sessions in its current start
    (`since`; a peak of an earlier start is no measure of this one), once read `readings` times. Admitting and raising ask two
    readings (a subpipeline just started has opened few yet); the state file's store line asks one, so it shows the sessions the store
    holds. A subpipeline not measured is charged its declared workers."""
    try:
        kept = json.loads(sessions_path(state).read_text())
    except (OSError, ValueError):
        return {}
    by_name = {subpipeline["name"]: (subpipeline["source"], subpipeline["target"]) for subpipeline in subpipelines}
    return {by_name[name]: one["peak"] for name, one in kept.items()
            if name in by_name and name in since and one.get("since") == since[name].isoformat() and one.get("readings", 0) >= readings}


STORE_NOTE_SECONDS = 600  # a store line in the state file every ten minutes: rows commit late, so a short window reads none


def store_note(memory: "Memory", reader_url: str | None, in_use: int, lanes: int, waiters: int | None, now: float,
               read=lambda url: database_writes(url)) -> str | None:
    """The store's line, every STORE_NOTE_SECONDS: the workers in use against the limit, the lanes at work, the rows written a minute over the
    window and the sessions waiting on locks (None when the database could not be read), so the limit is judged on what it
    yields. None between two lines, for the first reading (it has no window yet), for a store that could not be read (the
    window stays open from the last reading) and with no store declared."""
    limit = store_workers()
    if limit is None or not reader_url or (memory.writes and now - memory.writes[0] < STORE_NOTE_SECONDS):
        return None
    totals, before = read(reader_url), memory.writes
    if not totals:
        return None
    memory.writes = (now, totals)
    if not before:
        return None
    rate = writes_per_minute(before[1], totals, now - before[0])
    rows = ", ".join(f"{name} {per_minute:,.0f}" for name, per_minute in sorted(rate.items()) if per_minute) or "none"
    locks = "lock waiters unknown" if waiters is None else f"{waiters} waiting on locks"
    return f"store {os.environ.get(STORE)}: {in_use} of {limit} workers in use; {lanes} lanes at work; rows written a minute: {rows}; {locks}"


def capacity_profiles(path: Path = RULES / "load-jobs.yaml") -> dict[str, dict]:
    """The named compute sizes of the load jobs file (the AWS ECS task sizes the state machines run on)."""
    return jobs_file(path).get("capacity") or {}


def in_container() -> bool:
    return Path("/.dockerenv").exists()


def physical_gb() -> float:
    return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30


def capacity_of(name: str) -> tuple[float, float]:
    """The vCPUs and gigabytes of a capacity: a profile of the load jobs file, or `local`, this machine measured (half its
    memory, the rest being the operator's other work)."""
    if name == "local":  # in a container the memory seen is the whole allotment of the runtime: the operator's other work is outside it
        return os.cpu_count() or 1, physical_gb() if in_container() else physical_gb() / 2
    profiles = capacity_profiles()
    if name not in profiles:
        raise SystemExit(f"No capacity named {name}: local or {', '.join(sorted(profiles))}")
    return profiles[name]["vcpu"], profiles[name]["memory_gb"]


def bounds_for(name: str, worker_gb: float = WORKER_GB) -> tuple[int, int]:
    """The workers range of a capacity, for a worker of `worker_gb`."""
    return workers_range(*capacity_of(name), worker_gb)


def memory_free_fraction(text: str) -> float | None:
    """The share of memory free, from `memory_pressure` (macOS); None when it cannot be read."""
    found = re.search(r"memory free percentage: (\d+)%", text)
    return int(found.group(1)) / 100 if found else None


def pressure(load: float, cores: int, swap_used: float | None, relaxed: bool = False, memory_free: float | None = None) -> str:
    """How hard the machine is pressed: `high` above one and a half times the cores in load average, or three quarters
    of swap used while memory is short (a run behind its deadline is `relaxed` to twice the cores and nine tenths of swap),
    or under a tenth of memory free; `low` below three quarters of the cores with half the swap or plenty of memory free
    (four tenths); else `ok`. Swap used is a stock the system keeps long after the load that filled it has gone, so it
    presses only when memory is short too (or unreadable); the memory free is the reading of now."""
    heavy, swap_limit = (2.0, 0.9) if relaxed else (1.5, 0.75)
    short = memory_free is None or memory_free < 0.25
    if load > heavy * cores or (swap_used is not None and swap_used > swap_limit and short) or (memory_free is not None and memory_free < 0.10):
        return "high"
    roomy = swap_used is None or swap_used < 0.5 or (memory_free is not None and memory_free >= 0.40)
    return "low" if load < 0.75 * cores and roomy else "ok"


def machine_pressure(relaxed: bool = False) -> str:
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], check=False, capture_output=True,
                          text=True).stdout if sys.platform == "darwin" else ""
    memory = subprocess.run(["memory_pressure"], check=False, capture_output=True,
                            text=True).stdout if sys.platform == "darwin" else ""
    return pressure(os.getloadavg()[0], os.cpu_count() or 1, swap_fraction(swap), relaxed, memory_free_fraction(memory))


def clamped(subpipelines: list[dict], name: str, capacity: tuple[float, float] | None = None) -> list[dict]:
    """The subpipelines with each one's workers held to the named capacity's range, whatever the run mode: the load jobs file asks
    for what a subpipeline wants, the compute says what a task carries. Each subpipeline's range uses its own measured `worker_gb`
    where the load jobs file has one (`capacity` replaces the named compute, for a test)."""
    held = []
    for subpipeline in subpipelines:
        low, top = workers_range(*(capacity or capacity_of(name)), subpipeline.get("worker_gb", WORKER_GB))
        held.append({**subpipeline, "workers": min(max(subpipeline["workers"], low), top)})
    return held


def behind(elapsed: float, window: float, done: int, total: int) -> bool:
    """More of the window used than of the work done (by the subpipelines' `minutes`), with a tenth of slack."""
    return total > 0 and (elapsed >= window or elapsed / window > done / total + 0.1)  # a window that has run out is behind


def db_level(active: int, connections: int, max_connections: int, lock_waiters: int, longest_wait: float) -> str:
    """`high` when the database is pressed: three sessions waiting on locks, one waiting a minute, or four fifths of its
    connections in use. More workers on a store that is already locking only lengthens the queue."""
    return "high" if lock_waiters >= 3 or longest_wait >= 60 or connections >= 0.8 * max_connections else "ok"


def worst(machine: str, database: str) -> str:
    """Pressed if either is; room only when the machine has room and the database is not pressed."""
    return "high" if "high" in (machine, database) else machine


def database_load(reader_url: str | None) -> dict | None:
    """Active sessions, sessions waiting on locks and the longest wait, and connections against the limit, read as the
    diagnostic login (pg_monitor: sessions and locks, no table; never the owner or a runtime login); None when it cannot
    be read (no reading is no reason to wait). Prints no address."""
    if not reader_url:
        return None
    query = """select count(*) filter (where state = 'active'), count(*) filter (where wait_event_type = 'Lock'),
        coalesce(max(extract(epoch from now() - state_change)) filter (where wait_event_type = 'Lock'), 0), count(*),
        (select setting::int from pg_settings where name = 'max_connections') from pg_stat_activity where datname is not null"""
    try:
        import psycopg2

        with psycopg2.connect(reader_url.replace("postgresql+psycopg2", "postgresql"), connect_timeout=10) as conn, conn.cursor() as cur:
            cur.execute(query)
            active, waiters, longest, connections, limit = cur.fetchone()
        return {"active": active, "connections": connections, "max_connections": limit, "lock_waiters": waiters,
                "longest_wait": float(longest)}
    except Exception:  # noqa: BLE001  a driver error can quote the address: no reading
        return None


def clock() -> datetime:
    return datetime.now(ZoneInfo("America/New_York"))


# The `load` command as a process line shows it: `bezalel load`, or, in the loader image, the same command written as
# a python one-liner (`from bezalel.cli import main; sys.exit(main()) load`).
LOAD_COMMAND = re.compile(r"(?:edgar[-_]warehouse|bezalel)(?:\.cli import main; sys\.exit\(main\(\)\))? load ")


def free_slots(slots: int, own: int, outside: int) -> int:
    """The lanes still free: each subpipeline this load runs holds one, and so does each outside load."""
    return slots - own - outside


def outside_loads(own: list[dict] = (), listing: str | None = None) -> set[tuple[str, str, str | None]]:
    """Every `load` running on this machine that this load did not start, whoever started it, as (source, target, capture run): one load
    is one capture run of one source and target, however many of its processes (a `uv run` wrapper and its own) name it, and loads naming
    no capture run are one of their pair. A load whose capture run is one of the `own` subpipelines' (the ones this load runs now) is its
    own, and holds nothing from its siblings. `listing` is `ps -Ao args`, read when not given."""
    if listing is None:
        listing = subprocess.run(["ps", "-Ao", "args"], check=False, capture_output=True, text=True).stdout
    mine = {(subpipeline["source"], subpipeline["target"]): set().union(*(runs_of(s) for s in own if (s["source"], s["target"]) == (
        subpipeline["source"], subpipeline["target"]))) for subpipeline in own}
    found = set()
    for line in listing.splitlines():
        if LOAD_COMMAND.search(line) and (m := re.search(r"--source (\S+) --target (\S+)", line)):
            run = capture_run_of(line)
            if run and run in mine.get((m.group(1), m.group(2)), ()):
                continue
            found.add((m.group(1), m.group(2), run))
    return found


def external_loads(own: list[dict] = (), listing: str | None = None) -> set[tuple[str, str]]:
    """The (source, target) each outside load holds (`outside_loads`)."""
    return {(source, target) for source, target, _ in outside_loads(own, listing)}


def external_runs() -> dict[tuple[str, str], set[str]]:
    """The capture runs of the loads running on this machine, by (source, target): what tells a subpipeline's load from a sibling's."""
    listing = subprocess.run(["ps", "-Ao", "args"], check=False, capture_output=True, text=True).stdout
    found: dict[tuple[str, str], set[str]] = {}
    for line in listing.splitlines():
        if LOAD_COMMAND.search(line) and (m := re.search(r"--source (\S+) --target (\S+)", line)) and (run := capture_run_of(line)):
            found.setdefault((m.group(1), m.group(2)), set()).add(run)
    return found


def loading(subpipeline: dict, running: dict[tuple[str, str], set[str]]) -> bool:
    """Whether a load of this subpipeline runs now: one of its capture runs is loading (`external_runs`), so a sibling of its source and
    target that runs does not make it run."""
    runs = running.get((subpipeline["source"], subpipeline["target"]), set())
    return bool(runs and (runs & runs_of(subpipeline) or not runs_of(subpipeline)))


@dataclass
class Memory:
    """What the controller keeps from one cycle to the next."""
    finished: dict[str, tuple[int, datetime | None]] = field(default_factory=dict)  # a subpipeline's bundles done, and when seen to change
    limits_version: str | None = None  # the version of the limits last read
    limits_said: str | None = None  # the line about them the state file has yet to hold
    writes: tuple[float, dict[str, int]] | None = None  # the stores' cumulative rows written, and when (monotonic) they were read
    raised: set[str] = field(default_factory=set)  # raised with no limit stating it: once, since each move restarts the load


def headroom(workers: int, span: tuple[int, int], free: float | None, worker_gb: float) -> tuple[int, int]:
    """A running subpipeline's range: the capacity's, its top no higher than the free memory carries with one worker's share left over."""
    extra = 0 if free is None else max(0, int((free - WORKER_GB) / worker_gb + 1e-9))
    return span[0], min(span[1], workers + extra)


def gate_path(state: Path) -> Path:
    return state.with_name(state.name + ".gate")


def move_path(state: Path, name: str) -> Path:
    """The file that asks a running subpipeline to start again with another worker count."""
    return state.with_name(f"{state.name}.move-{name}")


def take_move(state: Path, name: str) -> int | None:
    """The worker count asked of a subpipeline, once: the request is removed as it is read."""
    try:
        count = int(move_path(state, name).read_text())
    except (OSError, ValueError):
        count = None
    move_path(state, name).unlink(missing_ok=True)
    return count


def last_starts(text: str, year: int) -> dict[str, datetime]:
    """When each subpipeline's load last started, from the `attempt N start` lines of the state file (a moved subpipeline writes one again)."""
    return {name: datetime.strptime(when, "%m-%d %H:%M:%S").replace(year=year, tzinfo=ZoneInfo("America/New_York"))
            for when, name in re.findall(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ET (\S+) attempt \d+ start", text, re.M)}


def wait_path(gate: Path) -> Path:
    return gate.with_name(gate.name + ".wait")


def urgent_path(gate: Path) -> Path:
    return gate.with_name(gate.name + ".urgent")


def urgent_waiting(gate: Path) -> bool:
    """A priority 1 subpipeline is waiting for the store: it holds `<gate>.urgent` shared."""
    with urgent_path(gate).open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def admitting(gate: Path) -> bool:
    """A subpipeline is being admitted: it waits for memory (it holds the wait file shared) or has not yet shown what it takes (the gate's
    lock is held through its settle window)."""
    for path in (gate, wait_path(gate)):
        with path.open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
    return False


def ask_move(subpipeline: dict, count: int, state: Path) -> bool:
    """Ask a running subpipeline's loop for `count` workers and end its load (the driver first, so that its exit is the signal's, then the
    workers it started, which can outlive it). The loop starts the load again, where it stopped. False when its load has already
    ended: nothing is left asked."""
    listing = process_listing()
    driver = load_driver(listing, subpipeline["source"], subpipeline["target"], runs_of(subpipeline))
    if not driver:
        return False
    move_path(state, subpipeline["name"]).write_text(str(count))
    try:
        os.kill(driver[0], signal.SIGTERM)
    except ProcessLookupError:
        move_path(state, subpipeline["name"]).unlink(missing_ok=True)
        return False
    for pid in load_pids(listing, subpipeline["source"], subpipeline["target"], runs_of(subpipeline)):
        if pid != driver[0]:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)
    return True


def stated_count(limits: dict, subpipeline: dict) -> int | None:
    """The workers stated for a subpipeline, never past what the store carries (or the subpipeline's own count where that is more): a count
    no start would be given is asked of none. None when no limit names the subpipeline."""
    want = limits.get("steps", {}).get(subpipeline["name"])
    carried = store_workers()
    return want if want is None or carried is None else min(want, max(carried, subpipeline["workers"]))


RAISE_STEP = 2  # the workers a running subpipeline gains in one move
KILLED = (-signal.SIGKILL, 128 + signal.SIGKILL)  # an attempt the system ended for memory, as a child or through a shell


def killed_in(state_text: str, name: str) -> bool:
    """Whether an attempt of the subpipeline was killed (the system ended it, the sign of too little memory): it is not raised again."""
    return re.search(rf"\b{re.escape(name)} attempt \d+ stopped rc=(-9|137)\b", state_text) is not None


def raise_wish(subpipeline: dict, count: int, *, idle_lane: bool, pressed: bool, killed: bool) -> int | None:
    """The workers a running subpipeline asks for when no limit names it: one step more, only when a lane stands idle (no other
    subpipeline can start, so none needs the share), the machine and the database are not pressed, and the subpipeline was never
    killed. Never above its `max_workers` (the store's workers when it has none). None when it asks for no more. The free memory and
    the store still bound what a raise is given."""
    if killed or pressed or not idle_lane:
        return None
    top = min(subpipeline.get("max_workers") or count + RAISE_STEP, store_workers() or count + RAISE_STEP)
    return min(count + RAISE_STEP, top) if top > count else None


def apply_limits(source: str | None, subpipelines: list[dict], state: Path, memory: Memory, read=load_limits.read) -> dict:
    """The limits the load follows from now (`load_limits`): a new version of its source is kept for the subpipelines and named in the
    state file once; a value that cannot be read, or is refused, leaves the last good one."""
    found = read(source) if source else None
    if source and not found and memory.limits_version is None:
        memory.limits_version = ""  # said once
        memory.limits_said = "limits cannot be read: the load jobs file's own stand until they are"
    if found and found[1] != memory.limits_version:
        value, memory.limits_version = found
        try:
            limits = load_limits.parse(value, subpipelines)
        except ValueError as wrong:
            memory.limits_said = f"limits refused: version {memory.limits_version}: {wrong}; the last ones stand"
        else:
            load_limits.keep(state, limits)
            memory.limits_said = f"limits applied: version {memory.limits_version}: {load_limits.said(limits)}"
    if memory.limits_said and state.exists():  # a state file is the load's own: nothing is written before the load begins it
        note(memory.limits_said, state)
        memory.limits_said = None
    return load_limits.applied(state)


def just_completed(memory: Memory, name: str, done: int, now: datetime) -> bool:
    """Whether a bundle of the subpipeline completed within BOUNDARY_MINUTES, seen here: the moment a move abandons next to nothing."""
    before = memory.finished.get(name)
    if before is None or before[0] != done:
        memory.finished[name] = (done, now if before else None)
    changed_at = memory.finished[name][1]
    return changed_at is not None and now - changed_at <= timedelta(minutes=BOUNDARY_MINUTES)


def control_cycle(subpipelines: list[dict], state: Path, memory: Memory, reader_url: str | None = None, source: str | None = None) -> None:
    """Follow the stated limits: move at most one running subpipeline to the workers stated for it, just after one of its bundles
    completes, never a subpipeline of one document or one bundle. A raise stays inside the free memory and what the store can still
    take, and none is made while a subpipeline is being admitted. A limit that names a subpipeline sets its count; one that none names is
    raised while a lane stands idle and the machine is not pressed (`raise_wish`); a killed subpipeline is not moved up."""
    limits = apply_limits(source, subpipelines, state, memory)
    if not state.exists():
        return
    listing = process_listing()
    over, now = done_subpipelines(state) | failed_subpipelines(state), clock()
    since = last_starts(state.read_text(), now.year)
    running = {s["name"]: (s, count) for s in subpipelines if s["name"] in since and s["name"] not in over
               for count in [load_workers(listing, s["source"], s["target"], runs_of(s))] if count}
    if not running:
        return
    starts = {name: since[name] for name in running}
    measure_store(state, reader_url, starts)
    held = session_charges(state, subpipelines, starts, readings=1)
    reading = database_load(reader_url)
    if said := store_note(memory, reader_url, workers_in_use(listing, held), len(running), (reading or {}).get("lock_waiters"), time.monotonic()):
        note(said, state)
    moved = False
    for name, (subpipeline, count) in running.items():
        text = subpipeline_log_text(name)
        progress = bundle_progress(text)
        boundary = progress is not None and just_completed(memory, name, progress[0], now)
        want = stated_count(limits, subpipeline)
        automatic = want is None
        if boundary and not moved and (automatic or want > count):
            killed = killed_in(state.read_text(), name)  # a killed subpipeline is never moved up: its next attempt starts with fewer
            if killed or automatic and name in memory.raised:
                continue
            if automatic:  # no limit names it: it asks for more only while the machine has room
                idle_lane = not queue(subpipelines, state)[1]  # only what this load runs could want the lane
                pressed = machine_pressure() == "high" or (reading or {}).get("lock_waiters", 0) >= 3
                want = raise_wish(subpipeline, count, idle_lane=idle_lane, pressed=pressed, killed=False)
        if moved or not boundary or want is None or want == count or subpipeline.get("one_document") or not movable(text):
            continue
        free = free_gb()
        if want > count:
            if admitting(gate_path(state)):  # the memory read now is not yet what the admitted subpipeline takes
                continue
            charges = session_charges(state, subpipelines, starts)
            left = store_left(listing, charges)
            if left is not None:  # its restart gets what is left and what it is charged: more asked would move it again
                want = min(want, left + charges.get((subpipeline["source"], subpipeline["target"]), count))
            if free is not None:  # a running subpipeline still growing to its measured peak holds that memory already
                free -= unreached_peaks(subpipelines, listing)
            want = headroom(count, (1, want), free, subpipeline.get("worker_gb", WORKER_GB))[1]
            if want <= count:
                continue
        if ask_move(subpipeline, want, state):
            note(f"controller moves {name} from {count} to {want} workers ({'a lane stands idle and memory is free' if automatic else 'stated limit'})", state)
            memory.finished.pop(name, None)
            if automatic:
                memory.raised.add(name)
            moved = True


def control(poll: int = 30) -> None:
    """The lane controller: a cycle every `poll` seconds for as long as the worker lives, following the limits of `LOAD_LIMITS`.
    A cycle that breaks is reported by its kind (a driver error can quote an address) and the next one goes on."""
    subpipelines, state, memory = load_jobs(), LOGS / f"chain-{RUN}.log", Memory()
    reader, source = STORES / "reader.env", os.environ.get("LOAD_LIMITS")
    while True:
        try:
            control_cycle(subpipelines, state, memory, data_url(load_env(reader)) if reader.exists() else None, source)
        except Exception as error:  # noqa: BLE001
            print(f"lane controller: {type(error).__name__}; next cycle", flush=True)
        time.sleep(poll)


def auto(subpipelines: list[dict], state: Path, slots: int, poll: int = 30, deadline: datetime | None = None,
         reader_url: str | None = None, connections: int = 250, bounds: tuple[int, int] | None = None,
         capacity: str = "local") -> int:
    """Watch the loads and start the next ready subpipeline whenever a slot is free and the machine is not pressed. One start
    a cycle: the load average lags, so a started subpipeline is counted running before the next is judged. Each subpipeline runs as
    `load_jobs.py --only <subpipeline> --workers <n>` (the attempt loop), with its own workers held to the capacity's
    range (`bounds`; the machine's own when not given); a running subpipeline's workers are not changed. With a `deadline`, a run
    behind its schedule (more of the window used than of the work done) is allowed twice the cores in load; at the
    deadline the miss is reported once, naming what is left, and the loads go on: a deadline never stops one (a stopped subpipeline
    loses the work of its attempt), and the run says how long after the deadline it finished. A subpipeline that uses up its attempts
    blocks what follows it and the rest carry on. Ends when every subpipeline is done (then the links tables and the master binding) or when
    nothing more can start."""
    def range_of(name: str) -> tuple[int, int]:
        return bounds or bounds_for(capacity, by_name[name].get("worker_gb", WORKER_GB))

    children: dict[str, subprocess.Popen] = {}
    failed: set[str] = set()
    by_name = {subpipeline["name"]: subpipeline for subpipeline in subpipelines}
    started, cycle, missed = clock(), 0, False
    total = sum(subpipeline["minutes"] for subpipeline in subpipelines)

    def spawn(name: str, count: int) -> None:
        children[name] = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--only", name,
                                           "--workers", str(count), "--capacity", capacity], start_new_session=True)

    while True:
        for name, child in list(children.items()):
            if child.poll() is not None:
                del children[name]
                if child.returncode != 0:
                    failed.add(name)
        done = done_subpipelines(state)
        if set(by_name) <= done:
            if deadline and clock() >= deadline:  # also when the deadline passed in this very cycle
                note(f"all subpipelines done {(clock() - deadline).total_seconds() / 60:.0f} min after the deadline", state)
            return 0
        if deadline and clock() >= deadline and not missed:
            missed = True  # said once; the loads go on (a subpipeline stopped now would lose the work its attempt has done)
            note(f"deadline {deadline:%H:%M} ET passed: still loading; left: {', '.join(sorted(set(by_name) - done))}", state)
        slow = bool(deadline) and behind((clock() - started).total_seconds(), (deadline - started).total_seconds(),
                                         sum(by_name[n]["minutes"] for n in done if n in by_name), total)
        reading = database_load(reader_url)
        database = db_level(**reading) if reading else "ok"
        if database == "high":
            note(f"database pressed: {reading['lock_waiters']} waiting on locks (longest {reading['longest_wait']:.0f} s), "
                 f"{reading['connections']} of {reading['max_connections']} connections", state)
        level = worst(machine_pressure(relaxed=slow), database)
        text = state.read_text() if state.exists() else ""
        measure_store(state, reader_url, {n: s for n, s in last_starts(text, clock().year).items() if n in children})
        estimate = estimates(subpipelines, measured(state.read_text()) if state.exists() else {})
        length = chain_length(subpipelines, estimate)
        cycle += 1
        if cycle % 10 == 1:
            running_now = {n for n in by_name if n not in done and (n in children or loading(by_name[n], external_runs()))}
            minutes_in = minutes_running(state.read_text() if state.exists() else "", running_now, clock())
            ends = clock() + timedelta(minutes=remaining(subpipelines, done, minutes_in, estimate))
            note(f"projected end {ends:%H:%M} ET (an estimate from the {len(measured(state.read_text()) if state.exists() else {})} "
                 f"subpipelines done){f' against the deadline {deadline:%H:%M} ET' if deadline else ''}; "
                 f"{reading['connections'] if reading else '?'} of {connections} target connections in use", state)
        outside = outside_loads([by_name[n] for n in children])
        busy = {(source, target) for source, target, _ in outside}
        free = free_slots(slots, len(children), len(outside))
        starts = ready(subpipelines, done, set(children), failed, 1, busy, estimate) if free > 0 and level != "high" else []
        for name in starts:
            low, top = range_of(name)
            count = min(max(by_name[name].get("workers", low), low), top)
            note(f"scheduler starts {name} (priority {by_name[name].get('priority', 3)}) at {count} workers", state)
            spawn(name, count)
        if not children and not busy and not ready(subpipelines, done, set(), failed, len(subpipelines)):
            left = sorted(set(by_name) - done)
            blockers = f"{', '.join(sorted(failed))} failed, so " if failed else "no subpipeline can follow what it waits for, so "
            note(f"scheduler stops: {blockers}{', '.join(left)} cannot start", state)
            return 1
        time.sleep(poll)


def bundle_progress(text: str) -> tuple[int, int] | None:
    """(bundles done, bundles in all) from a subpipeline's log: the `run ... complete in` lines, and the bundles an earlier
    attempt already loaded, against the last `Bundle i/N:` line. None when the log names no bundles. Of a subpipeline with several deliveries, the
    delivery it is at (after the log's last `Input` line)."""
    text = re.split(r"^Input \d+/\d+: .*$", text, flags=re.M)[-1]
    found = re.findall(r"^Bundle \d+/(\d+):", text, re.M)
    finished = len(re.findall(r"^\s+run \S+ complete in", text, re.M)) + len(re.findall(r"^Bundle \d+/\d+: all \d+ documents already loaded", text, re.M))
    return (finished, int(found[-1])) if found else None


def percent_done(text: str) -> float | None:
    """How far a subpipeline is through all its deliveries, from its log: those finished and the share of the bundles of the one it is at,
    each delivery counted alike. None when the log names neither."""
    inputs, progress = re.findall(r"^Input (\d+)/(\d+): ", text, re.M), bundle_progress(text)
    if not inputs and not progress:
        return None
    at, total = map(int, inputs[-1]) if inputs else (1, 1)
    over = re.search(r"^Done: ", re.split(r"^Input \d+/\d+: .*$", text, flags=re.M)[-1], re.M)
    within = 1.0 if over else min(1.0, progress[0] / progress[1]) if progress else 0.0  # a run finished first also counts its bundle
    return 100 * (at - 1 + within) / total


def subpipeline_log_text(name: str) -> str:
    log = LOGS / f"chain-{RUN}-{name}.log"
    return log.read_text() if log.exists() else ""


def movable(text: str) -> bool:
    """A subpipeline may be moved (stopped and started again with another worker count) only when its log names more than one bundle: a
    move abandons the bundles in flight, so a subpipeline of one bundle, or one that has named none yet, would lose everything it has done
    and start over. Two such subpipelines were moved ten times in two hours and never finished."""
    progress = bundle_progress(text)
    return progress is not None and progress[1] > 1


def bundles_run(text: str) -> int:
    """The bundles this attempt ran (its `run ... complete in` lines), not the ones an earlier attempt already loaded."""
    return len(re.findall(r"^\s+run \S+ complete in", text, re.M))


def minutes_left(done: int, total: int, elapsed: float, ran: int) -> float | None:
    """The minutes left at this attempt's rate: its minutes over the bundles it ran (`ran`), for the bundles not yet done.
    None before it has run one (no rate yet); the bundles an earlier attempt skipped never enter the rate."""
    return None if ran <= 0 else max(total - done, 0) * elapsed / ran


def writes_per_minute(before: dict[str, int], after: dict[str, int], seconds: float) -> dict[str, float]:
    """Rows written a minute in each store, from two readings of its cumulative inserts, updates and deletes."""
    return {name: max(after.get(name, count) - count, 0) * 60.0 / seconds for name, count in before.items()}


def cpu_seconds(text: str) -> float:
    """The CPU time of the processes in `ps -o time=` output (`M:SS.ss` or `H:MM:SS.ss`, one per line), summed."""
    total = 0.0
    for line in text.split():
        try:
            days, _, clock_part = line.rpartition("-")
            parts = [float(part) for part in clock_part.split(":")]
        except ValueError:  # a time that is not one: no CPU counted, never an exception for the whole listing
            continue
        total += sum(value * 60 ** index for index, value in enumerate(reversed(parts))) + (float(days) * 86400 if days else 0.0)
    return total


def cpu_percent(before: float, after: float, seconds: float) -> float:
    """CPU percent over a window, from the CPU time used in it (`ps` shows a lifetime average, which hides work)."""
    return max(after - before, 0.0) / seconds * 100.0


def store_of(target: str) -> str:
    """The store a target writes: the silver target writes silver; every other target is mastering's, in MDM."""
    return "silver" if target == "silver" else "mdm"


def outlook(left: float | None, elapsed: float, bound: int, attempt: int, attempts: int) -> str:
    """A warning when the minutes left at the current rate exceed the time its remaining attempts allow (an attempt is
    `bound` minutes; a stopped one resumes where it stopped). Empty when it fits, or when there is no rate yet."""
    remaining = max(bound - elapsed, 0.0) + bound * (attempts - attempt)
    if left is None or left <= remaining:
        return ""
    return (f"needs about {left:.0f} min but has {remaining:.0f} min left in its {attempts - attempt} remaining attempts: "
            "raise its workers or its minutes")


IDLE_MINUTES = 10  # a session or a log silent this long is not work


def application_name(subpipeline: str) -> str:
    """The tag every database session of a subpipeline carries (libpq reads PGAPPNAME), so the store says whose a session is."""
    return f"chain-{subpipeline}"


def summarize_sessions(rows) -> dict[str, dict]:
    """Each subpipeline's sessions from rows of (application_name, state, wait event type, wait event, seconds since the last state
    change, statement): how many are active or idle in a transaction, the minutes since any changed, the commonest wait, and the
    newest statement by its verb and table only, never a value."""
    found: dict[str, dict] = {}
    for tag, state, wtype, wevent, seconds, statement in rows:
        if not str(tag).startswith("chain-"):
            continue
        one = found.setdefault(tag[len("chain-"):], {"active": 0, "idle_in_transaction": 0, "changed_min": None, "waits": Counter(),
                                                     "statement": "", "newest": None, "lock_waiting": 0})
        if state == "active":
            one["active"] += 1
            one["waits"][f"{wtype}:{wevent}" if wtype else "-"] += 1
        elif state == "idle in transaction":
            one["idle_in_transaction"] += 1
            one["waits"][f"{wtype}:{wevent}" if wtype else "-"] += 1
        if state in ("active", "idle in transaction"):
            one["lock_waiting"] += wtype == "Lock"
            minutes = max(float(seconds), 0.0) / 60
            one["changed_min"] = minutes if one["changed_min"] is None else min(one["changed_min"], minutes)
            if one["newest"] is None or minutes < one["newest"]:
                shape = re.match(r"\s*(insert\s+into|update|delete\s+from|select\b.*?\bfrom|copy)\s+([\w.\"]+)", statement or "", re.I | re.S)
                one["newest"], one["statement"] = minutes, (
                    f"{shape.group(1).split()[0].lower()} {shape.group(2)}" if shape else (statement or "").split(" ")[0].lower())
    return {subpipeline: {"active": one["active"], "idle_in_transaction": one["idle_in_transaction"], "lock_waiting": one["lock_waiting"],
                   "changed_min": 1e9 if one["changed_min"] is None else one["changed_min"], "statement": one["statement"],
                   "wait": one["waits"].most_common(1)[0][0] if one["waits"] else "-"} for subpipeline, one in found.items()}


def subpipeline_sessions(reader_url: str) -> dict[str, dict] | None:
    """The sessions of every load job, read as the diagnostic login (state, wait and statement shape, never a value); None when
    they cannot be read."""
    import psycopg2

    try:
        with psycopg2.connect(reader_url.replace("postgresql+psycopg2", "postgresql"), connect_timeout=10) as conn, conn.cursor() as cur:
            cur.execute("""SELECT application_name, state, wait_event_type, wait_event,
                                  extract(epoch FROM now() - state_change), left(query, 200)
                           FROM pg_stat_activity WHERE application_name LIKE 'chain-%%' AND state IS NOT NULL AND pid <> pg_backend_pid()""")
            return summarize_sessions(cur.fetchall())
    except Exception:  # noqa: BLE001  a driver error can quote the address: no reading
        return None


def verdict_kind(log_age: float, cpu: float, lock_waiters: int, evidence: dict | None = None) -> str:
    """A subpipeline's state by its own evidence, never by a neighbour's: `locked` (a session of its own waits on a lock while the store has three
    or more waiting), `progressing` (its processes work, its log moved, or one of its own database sessions is active or changed
    state lately) or `stalled` (none of them). A subpipeline whose work is on the database side uses no CPU and writes no log, so its own
    sessions are the evidence."""
    if lock_waiters >= 3 and evidence and evidence["lock_waiting"]:  # three waiting is the scheduler's own threshold: one is normal
        return "locked"
    if cpu >= 5 or log_age < IDLE_MINUTES or (evidence and (evidence["active"] > 0 or evidence["changed_min"] < IDLE_MINUTES)):
        return "progressing"
    return "stalled"


WAIT_CAUSES = (("IO:", "the store reads the table from disk (cache misses): the store's disk is the limit, not this subpipeline"),
               ("Lock:", "another session holds a lock this subpipeline needs"),
               ("LWLock:", "a short internal lock of the database under many writers"),
               ("Client:", "client-bound: the subpipeline's own round trips or compute, while the database is idle"))


def five_whys(name: str, kind: str, elapsed: float, bound: int, log_age: float, cpu: float, evidence: dict | None) -> list[str]:
    """Why this subpipeline reads as it does, five links, each from a reading: never a guess. A link that cannot be read says what
    would read it."""
    late = f", past its bound of {bound} min" if elapsed > bound else ""
    why = [f"{name} is {kind}{late}: its log is {log_age:.0f} min old and its processes use {cpu:.0f}% CPU"]
    if evidence is None:
        return why + ["it has no database session: none carries the tag chain-" + name,
                      "so it is asking the database for nothing, and its processes are idle",
                      "nothing it could be waiting on can be read from the database",
                      "not measured: read its log and its processes; no session and no CPU is no sign of work"]
    states = f"{evidence['active']} active and {evidence['idle_in_transaction']} idle in a transaction"
    last = "none" if evidence["changed_min"] >= 1e8 else f"{evidence['changed_min']:.1f} min ago"
    why.append(f"its database sessions: {states}; the last state change {last}")
    why.append(f"its latest statement: {evidence['statement'] or 'none'}")
    wait = evidence["wait"]
    why.append("it waits on " + (wait if wait != "-" else "nothing: the database is running its statement"))
    cause = next((words for prefix, words in WAIT_CAUSES if wait.startswith(prefix)), None)
    if kind == "stalled" and evidence["active"] + evidence["idle_in_transaction"] == 0:
        cause = "no session of this subpipeline is doing anything: it is between bundles or stopped"
    why.append(cause or ("the database is running its statement" if wait == "-" else f"not measured: the wait {wait} has no cause named here"))
    return why


def verdict(elapsed: float, bound: int, log_age: float, cpu: float, lock_waiters: int, evidence: dict | None = None) -> str:
    """The words of `verdict_kind`; being past the subpipeline's bound is said first."""
    late = f"past its bound of {bound} min; " if elapsed > bound else ""
    kind = verdict_kind(log_age, cpu, lock_waiters, evidence)
    if kind == "locked":
        return f"{late}waiting on database locks ({lock_waiters} sessions on the store)"
    if kind == "progressing":
        return f"{late}progressing"
    return f"{late}no sign of work: no CPU, no session of its own working, log silent for {log_age:.0f} min"


def store_databases() -> tuple[str, ...]:
    """The databases the stores live in, each store a schema of one of them."""
    from bezalel.database_connections import DATABASES

    return tuple(DATABASES)




def database_writes(reader_url: str) -> dict[str, int]:
    """Each store's cumulative rows inserted, updated and deleted, read as the diagnostic login (statistics, no table), by
    the schema that holds the store."""
    import psycopg2

    from bezalel.database_connections import SCHEMA_STORES

    totals = {}
    for name in store_databases():
        url = in_database(reader_url.replace("postgresql+psycopg2", "postgresql"), name)
        try:
            with psycopg2.connect(url, connect_timeout=10) as conn, conn.cursor() as cur:
                cur.execute("SELECT schemaname, coalesce(sum(n_tup_ins + n_tup_upd + n_tup_del), 0) FROM pg_stat_user_tables GROUP BY 1")
                for schema, count in cur.fetchall():
                    if schema in SCHEMA_STORES:
                        totals[SCHEMA_STORES[schema]] = totals.get(SCHEMA_STORES[schema], 0) + int(count)
        except Exception:  # noqa: BLE001  a driver error can quote the address: no reading for this database
            continue
    return totals


def session_summary(rows: list[tuple[str, str, int]]) -> dict[str, dict[str, int]]:
    """Each store's sessions by what they do: working (active), or waiting on the client (idle, or idle in a
    transaction): a session waiting on the client has asked the database for nothing, so the work is on the client."""
    summary: dict[str, dict[str, int]] = {}
    for database, state, count in rows:
        counts = summary.setdefault(database, {"active": 0, "waiting_on_client": 0})
        counts["active" if state == "active" else "waiting_on_client"] += count
    return summary


def session_note(database: str, counts: dict[str, int]) -> str:
    note = f"{database}: {counts['active']} sessions working, {counts['waiting_on_client']} waiting on the client"
    return note + ": client-bound, not the database" if counts["waiting_on_client"] > counts["active"] else note


def database_sessions(reader_url: str) -> dict[str, dict[str, int]]:
    """Sessions of the loads on each store by state, read as the diagnostic login (state only, never a query)."""
    import psycopg2

    try:
        with psycopg2.connect(reader_url.replace("postgresql+psycopg2", "postgresql"), connect_timeout=10) as conn, conn.cursor() as cur:
            cur.execute("""SELECT datname, state, count(*) FROM pg_stat_activity WHERE datname = ANY(%s)
                           AND usename <> current_user AND state IS NOT NULL GROUP BY 1, 2""", (list(store_databases()),))
            return session_summary(cur.fetchall())
    except Exception:  # noqa: BLE001  a driver error can quote the address: no reading
        return {}


def window_cpu(before: dict[int, float], after: dict[int, float]) -> float:
    """CPU seconds used in a window by the processes present in both readings: one that began in the window has only
    its lifetime to show, which is not the window's."""
    return sum(max(after[pid] - used, 0.0) for pid, used in before.items() if pid in after)


def is_load_process(args: str, source: str, target: str, runs: set[str] | None = None) -> bool:
    """A process of the platform's load of one source and target: its driver or a worker, never another command that
    happens to carry the same words. With `runs` (a subpipeline's capture runs) only a process naming one of those runs, since
    subpipelines of one source and target that run together differ by the capture run each is loading. A run's worker names its load's
    capture run, so it is found with its driver gone; a process naming none is found by parentage (`load_pids`)."""
    return bool(re.search(r"edgar[-_]warehouse|bezalel", args)) and bool(
        re.search(rf"--source {re.escape(source)} --target {re.escape(target)}( |$)", args)) and (
        not runs or capture_run_of(args) in runs)


def capture_run_of(args: str) -> str | None:
    found = re.search(r"--capture-run (\S+)", args)
    return found.group(1) if found else None


def load_pids(listing: str, source: str, target: str, runs: set[str] | None = None) -> dict[int, float]:
    """The CPU seconds of every process of the load of one source and target: its driver, its runs'
    workers, and every process descended from them (a pool process's command line names no source). `listing` is `ps -Ao pid,ppid,time,rss,args`."""
    rows = {}
    for line in listing.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit():
            rows[int(parts[0])] = (int(parts[1]), cpu_seconds(parts[2]), parts[4] if len(parts) == 5 else "")
    found = {pid for pid, (_, _, args) in rows.items() if is_load_process(args, source, target, runs)}
    grown = True
    while grown:
        grown = False
        for pid, (parent, _, _) in rows.items():
            if pid not in found and parent in found:
                found.add(pid)
                grown = True
    return {pid: rows[pid][1] for pid in sorted(found)}


def held_gb(listing: str, source: str, target: str, runs: set[str] | None = None) -> float | None:
    """The resident memory, in GB, of the running load of one source and target (its driver and the workers it started), from
    `listing` (`ps -Ao pid,ppid,time,rss,args`, rss in KB); None when no such load runs."""
    rss = {}
    for line in listing.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4 and parts[0].isdigit() and parts[3].isdigit():
            rss[int(parts[0])] = int(parts[3])
    pids = load_pids(listing, source, target, runs)
    return sum(rss.get(pid, 0) for pid in pids) / 2**20 if pids else None


def unreached_peaks(subpipelines: list[dict], listing: str, besides: str | None = None) -> float:
    """The gigabytes the running subpipelines (other than `besides`) have yet to reach of their measured `peak_gb`: each one's peak less
    the resident memory its driver and workers hold now (`held_gb`)."""
    held = 0.0
    for subpipeline in subpipelines:
        if "peak_gb" not in subpipeline or subpipeline["name"] == besides:
            continue
        now = held_gb(listing, subpipeline["source"], subpipeline["target"], runs_of(subpipeline))
        if now is not None:
            held += max(0.0, subpipeline["peak_gb"] - now)
    return held


@contextlib.contextmanager
def sampled_peak(source: str, target: str, runs: set[str] | None = None):
    """While the block runs, the most resident memory the load of one source and target is seen to hold, read every
    `PEAK_SAMPLE_SECONDS`: a list whose one value is the peak in GB so far. A peak between two readings is missed, and resident
    memory counts a page the processes share once for each, so the sum can be more than the memory they take together."""
    peak, done = [0.0], threading.Event()

    def sample() -> None:
        while not done.wait(PEAK_SAMPLE_SECONDS):
            with contextlib.suppress(Exception):  # a reading that fails is skipped: it never fails the load
                now = held_gb(process_listing(), source, target, runs)
                if now is not None:
                    peak[0] = max(peak[0], now)

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield peak
    finally:
        done.set()
        thread.join()


def process_listing() -> str:
    return subprocess.run(["ps", "-Ao", "pid,ppid,time,rss,args"], check=False, capture_output=True, text=True).stdout


def load_driver(listing: str, source: str, target: str, runs: set[str] | None = None) -> tuple[int, int | None] | None:
    """The pid and the `--workers` of the running load's driver of one source and target, from its command line; a `--prerequisites`, which
    loads nothing, is none."""
    for line in listing.splitlines():
        parts = line.split(None, 4)
        if (len(parts) == 5 and parts[0].isdigit() and LOAD_COMMAND.search(parts[4]) and is_load_process(parts[4], source, target, runs)
                and not re.search(r" --prerequisites( |$)", parts[4])):
            found = re.search(r"--workers (\d+)", parts[4])
            return int(parts[0]), int(found.group(1)) if found else None
    return None


def load_workers(listing: str, source: str, target: str, runs: set[str] | None = None) -> int | None:
    """The `--workers` the running load of one source and target was started with."""
    driver = load_driver(listing, source, target, runs)
    return driver[1] if driver else None


def process_use(source: str, target: str, runs: set[str] | None = None) -> tuple[dict[int, float], float]:
    """Each process's CPU seconds so far, by pid, and the memory in MB, of the load running one source and target (its
    driver and the workers it started); two readings give the CPU percent."""
    listing = process_listing()
    seconds = load_pids(listing, source, target, runs)
    memory = 0.0
    for pid in seconds:
        footprint = subprocess.run(["footprint", "-p", str(pid)], check=False, capture_output=True, text=True).stdout \
            if sys.platform == "darwin" else ""
        sized = re.search(r"Footprint: ([\d.]+) (KB|MB|GB)", footprint)
        rss = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], check=False, capture_output=True, text=True).stdout.strip()
        memory += float(sized.group(1)) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[sized.group(2)] if sized else int(rss or 0) / 1024
    return seconds, memory


WRITES_NOTE = "rows written a minute are counted when a transaction commits, so a long transaction shows none until it ends"


def machine_reading() -> dict:
    """The machine now: one-minute load average, cores, and the share of memory free (macOS's own reading, else the
    container's; None where it cannot be read)."""
    if sys.platform == "darwin":
        free = memory_free_fraction(subprocess.run(["memory_pressure"], check=False, capture_output=True, text=True).stdout)
    else:
        free = free_share()
    return {"load": os.getloadavg()[0], "cores": os.cpu_count() or 1, "memory_free": free}


def status_snapshot(subpipelines: list[dict], state: Path, reader_url: str | None, sample: int = 20) -> dict:
    """What every subpipeline and the stores are doing, as plain data: each subpipeline's state (`done`, `waiting`, or the kind of its
    verdict while it runs) and, for each running subpipeline, how long, how far, how fast, what it holds and its verdict. The
    log gives the bundles done and the minutes left; the database (two readings `sample` seconds apart) the rows written a
    minute; the processes their CPU and memory; the log's file its age. `status_lines` writes it as text."""
    text = state.read_text() if state.exists() else ""
    lines = text.splitlines()
    done = done_subpipelines(state, lines=lines)
    failed = failed_subpipelines(state, lines=lines)
    lanes = taken_by(state, lines=lines)
    started = {}
    for found in re.finditer(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ET (\S+) attempt (\d+) start", text, re.M):
        started[found.group(2)] = (datetime.strptime(found.group(1), "%m-%d %H:%M:%S").replace(year=clock().year), int(found.group(3)))
    busy = external_runs()
    running = [s for s in subpipelines if s["name"] not in done and s["name"] in started and loading(s, busy)]
    began_here = set(re.findall(r"^\S+ \S+ ET (\S+) attempt \d+ start", "\n".join(lines[this_load(lines)[0] + 1:]), re.M))
    unseen = [s["name"] for s in subpipelines if s["name"] not in done and s["name"] not in failed and s["name"] in began_here
              and not loading(s, busy)]  # started by this load, its load not among this machine's processes
    before = database_writes(reader_url) if reader_url else {}
    cpu_before = {s["name"]: process_use(s["source"], s["target"], runs_of(s))[0] for s in running}
    time.sleep(sample if before or running else 0)
    rate = writes_per_minute(before, database_writes(reader_url), sample) if before else {}
    pressure = database_load(reader_url) or {}
    waiters = pressure.get("lock_waiters", 0)
    listing = process_listing()
    sessions = database_sessions(reader_url) if reader_url else {}
    tagged = (subpipeline_sessions(reader_url) or {}) if reader_url else {}
    rows = []
    for subpipeline in running:
        began, attempt = started[subpipeline["name"]]
        elapsed = (clock().replace(tzinfo=None) - began).total_seconds() / 60
        log = LOGS / f"chain-{RUN}-{subpipeline['name']}.log"
        age = (time.time() - log.stat().st_mtime) / 60 if log.exists() else elapsed
        progress = bundle_progress(log.read_text()) if log.exists() else None
        seconds, memory = process_use(subpipeline["source"], subpipeline["target"], runs_of(subpipeline))
        cpu = cpu_percent(0.0, window_cpu(cpu_before[subpipeline["name"]], seconds), sample)
        store = store_of(subpipeline["target"])
        mine = rate.get(store, 0.0)
        sharing = [o["name"] for o in running if o is not subpipeline and store_of(o["target"]) == store]
        evidence = tagged.get(subpipeline["name"])
        kind = verdict_kind(age, cpu, waiters, evidence)
        one = len(subpipeline.get("deliveries", ())) < 2  # a subpipeline of several deliveries does not know the bundles still to come
        left = minutes_left(*progress, elapsed, bundles_run(log.read_text())) if one and progress and progress[1] > 1 else None
        rows.append({
            "name": subpipeline["name"], "lane": lanes.get(subpipeline["name"], "-"), "attempt": attempt, "attempts": subpipeline["attempts"],
            "workers": load_workers(listing, subpipeline["source"], subpipeline["target"], runs_of(subpipeline))
                       or subpipeline.get("workers", 2),
            "elapsed": elapsed, "bound": subpipeline["minutes"], "bundles": progress, "left": left,
            "percent_done": percent_done(log.read_text()) if log.exists() else None,
            "processes": len(seconds), "cpu": cpu, "memory_mb": memory, "store": store, "rows_per_min": mine,
            "shared_with": sharing, "log_age": age, "kind": kind, "evidence": evidence,
            "why": five_whys(subpipeline["name"], kind, elapsed, subpipeline["minutes"], age, cpu, evidence),
            "verdict": verdict(elapsed, subpipeline["minutes"], age, cpu, waiters, evidence),
            "warning": outlook(left, elapsed, subpipeline["minutes"], attempt, subpipeline["attempts"])})
    kinds = {row["name"]: row["kind"] for row in rows}
    names = {s["name"] for s in subpipelines}
    return {"run": RUN, "time": f"{clock():%H:%M}", "total": len(subpipelines), "done": len(done & names), "failed": len(failed & names),
            "complete": load_complete(text), "writes": rate,
            "lock_waiters": waiters, "database": pressure, "sessions": sessions, "machine": machine_reading(), "running": rows, "unseen": unseen,
            "steps": [{"name": s["name"], "lane": lanes.get(s["name"], "-"), "source": s["source"], "waits_for": sorted(s.get("waits_for") or []),
                       "state": "done" if s["name"] in done else "failed" if s["name"] in failed and s["name"] not in kinds
                       else kinds.get(s["name"], "waiting")} for s in subpipelines]}


def status_lines(snapshot: dict) -> list[str]:
    """One report line a running subpipeline: how long, how far, how fast, what it holds, and a verdict from the evidence."""
    rate, running = snapshot["writes"], snapshot["running"]
    lines = [f"run {snapshot['run']} — {snapshot['time']} ET: {len(running)} running, "
             f"{snapshot['done']} of {snapshot['total']} done; "
             f"database writes a minute: " + (", ".join(f"{k} {v:,.0f}" for k, v in rate.items() if v) or "none") +
             f"; lock waiters {snapshot['lock_waiters']} ({WRITES_NOTE})"]
    lines += [f"  {session_note(name, counts)}" for name, counts in sorted(snapshot["sessions"].items())
              if counts["active"] + counts["waiting_on_client"] > 1]
    for row in running:
        progress, left = row["bundles"], row["left"]
        wrote = f"{row['store']} {row['rows_per_min']:,.0f} rows/min" + (
            f" shared with {', '.join(row['shared_with'])}" if row["shared_with"] else "")
        shown = (f"bundles {progress[0]} of {progress[1]}" + (f", about {left:.0f} min left" if left else "")
                 if progress and progress[1] > 1 else "one document, so its log shows no progress; the database does")
        if row["percent_done"] is not None:
            shown = f"{row['percent_done']:.0f}% of its deliveries done" + (f", at {shown}" if progress and progress[1] > 1 else "")
        use = f"{row['processes']} processes, {row['cpu']:.0f}% CPU, {row['memory_mb']:,.0f} MB"
        lines.append(f"  {row['name']} (lane {row['lane']}, attempt {row['attempt']}, {row['workers']} workers): {row['elapsed']:.0f} min of {row['bound']}; "
                     f"{shown}; {use}; wrote {wrote}; log {row['log_age']:.0f} min old; "
                     + row["verdict"] + (f"; {row['warning']}" if row["warning"] else ""))
        if row["kind"] != "progressing" or row["elapsed"] > row["bound"]:  # something is wrong: every why, symptom to cause
            lines += [f"      why {number}: {words}" for number, words in enumerate(row["why"], 1)]
        elif row["evidence"]:
            lines.append(f"      {row['why'][1]}; {row['why'][2]}")
    lines += [f"  {name}: started and not finished, and no load of it is among this machine's processes: read the status where it runs "
              "(a load started by load.sh runs in the pipeline's worker container), or it is between attempts" for name in snapshot["unseen"]]
    return lines


def status(subpipelines: list[dict], state: Path, reader_url: str | None, sample: int = 20) -> list[str]:
    return status_lines(status_snapshot(subpipelines, state, reader_url, sample))


def status_inputs() -> tuple[Path, str | None, str]:
    """What a read-only status needs: the state file to count (set aside when it was not written for this store), the
    reader login's URL (None when there is no reader login), and a notice for the operator (empty when none). Only the
    reader login is used: nothing is written."""
    state = LOGS / f"chain-{RUN}.log"
    reader = STORES / "reader.env"
    reader_url = data_url(load_env(reader)) if reader.exists() else None
    notice = ""
    if reader_url and state.exists():  # the file the next run would set aside is no evidence about this store
        try:
            if state_verdict(state.read_text(), store_id(reader_url), database_generation(reader_url)) == "set aside":
                notice = (f"{state.name} was not written for this store (another store, a database made again, or no marker): "
                          "the next run sets it aside, and its done lines are not counted here")
                state = state.with_name(state.name + ".not-this-store")
        except ValueError:
            pass
    return state, reader_url, notice


def forced_at() -> str:
    """The time (UTC, the engine's `--as-of` form) a forced load is named by: taken once, so every attempt of it names one run."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def carried(subpipelines: list[dict], capacity: str = "local") -> tuple[int, str]:
    """The workers a compute carries and what limits them (`store` when the database carries fewer, `memory` when worker-sized
    shares of memory carry fewer than the vCPUs allow, else `vcpu`). A worker's size is the load jobs file's measured `worker_gb`
    (the widest subpipeline's), else half a gigabyte."""
    worker_gb = max((subpipeline.get("worker_gb", WORKER_GB) for subpipeline in subpipelines), default=WORKER_GB)
    vcpu, memory_gb = capacity_of(capacity)
    workers = bounds_for(capacity, worker_gb)[1]
    by_store = store_workers()
    if by_store is not None and by_store < workers:  # the database carries fewer than the compute: it is the limit
        return by_store, "store"
    return workers, ("memory" if int(memory_gb / worker_gb + 1e-9) <= int(vcpu * WORKERS_PER_VCPU) else "vcpu")


def worker_budget(subpipelines: list[dict], capacity: str = "local") -> dict:
    """The worker limit with what sets it, for the monitor: the workers every lane together may hold, and its limit (the store,
    the compute's memory or its vCPUs)."""
    workers, limit = carried(subpipelines, capacity)
    return {"workers": max(1, workers), "limit": limit}


def capture_of(subpipeline: dict) -> str:
    """The subpipeline's capture folder under the captures folder, which a load reads where it is: on this disk or in S3."""
    return f"{captures().rstrip('/')}/{subpipeline['capture']}"


@functools.cache
def reading_of(source: str) -> dict:
    """A source's rules, read once a process: a forced load asks them for each of thousands of deliveries."""
    from bezalel.rules import files

    return files.source(source)


@functools.cache
def bundle_count(source: str, target: str, capture: str) -> int:
    """The bundles a delivery is cut into, by the engine's own cut: the places a forced load's revisions take for it."""
    from bezalel.mdm import raw_capture
    from bezalel.rules import loading

    try:
        cut = loading.cut_bundles(reading_of(source), target, raw_capture.located(capture))
    except (FileNotFoundError, ValueError):  # S3 answers a missing object with a ValueError
        if capture_folders.RECEIPTS in capture_folders.located(capture).files(""):
            raise  # held but unreadable: a guessed count would rank deliveries wrongly
        return 1  # a capture this place does not hold: its own load stops on it
    return max(1, len(cut))


def arguments(subpipeline: dict) -> list[str]:
    args = ["--source", subpipeline["source"], "--target", subpipeline["target"], "--capture", capture_of(subpipeline),
            "--capture-run", subpipeline["capture_run"], "--stores", str(STORES),
            "--workers", str(subpipeline["workers"]), "--bundles", str(subpipeline["bundles"]), "--minutes", str(subpipeline["minutes"]),
            "--defer-builds"]  # the derived and links tables are built once, in `finish`
    for document in subpipeline.get("documents") or ():
        args += ["--document", document]
    if "revision" in subpipeline and not os.environ.get(FORCE):
        args += ["--revision", str(subpipeline["revision"])]
    # Each bundle of a delivery publishes above the one before it: a subject two bundles both hold is two publications in
    # order, not one revision with two contents. A forced load steps one place, inside the delivery's own places; a
    # captured revision steps one second, and only one on the time scale has the room.
    if os.environ.get(FORCE):
        args += ["--bundle-step", "1"]
    elif capture_folders.on_time_scale(subpipeline.get("revision", 0)):
        args += ["--bundle-step", str(capture_folders.SECOND)]
    for name, value in (subpipeline.get("facts") or {}).items():
        args += ["--fact", f"{name}={value}"]
    if os.environ.get(FORCE):  # a forced load: the Change Journal is ignored and every document is processed again
        # The engine names a forced capture run `<run>+force-<its time>`: one time for every attempt, so all of them are one
        # publication. Each attempt prepares every document again (`--all`), those an earlier attempt loaded too.
        # A forced load is a new publication: the engine refuses one revision with other content (the run name changes, and a
        # source's quarters each publish their own), so each delivery's revision is the forced time and its first bundle's
        # place (`capture_folders.revision`). The place has a fixed width, so a later forced load ranks above an earlier one
        # however many dated folders add deliveries, and a folder captured after a forced load ranks above it.
        at = datetime.fromisoformat(os.environ[FORCE]).astimezone(timezone.utc)
        args += ["--force", "--as-of", os.environ[FORCE], "--revision", str(capture_folders.revision(at, subpipeline.get("position", 0)))]
    return args


def note(message: str, state: Path) -> None:
    line = f"{datetime.now(ZoneInfo('America/New_York')):%m-%d %H:%M:%S} ET {message}"
    print(line, flush=True)
    with state.open("a") as handle:
        handle.write(line + "\n")


def run(args: list[str], env: dict, log: Path | None = None, append: bool = False) -> int:
    with (log.open("a" if append else "w") if log else open(os.devnull, "w")) as out:
        return subprocess.run([*ENGINE, *args], env=env, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT).returncode


NO_DELIVERY = "no complete folder matches its inputs"


def prerequisites(subpipeline: dict, env: dict, today: datetime | None = None) -> str:
    """Whether each delivery of the subpipeline has its captured folder, and, for a feed that delivers a folder a day (`daily-<date>`), whether today's (ET) is there: a daily run needs it."""
    try:
        parts = loads(subpipeline)
    except ValueError as refused:  # a named document no folder lists
        return f"Load stopped: {refused}"
    line = "; ".join(prerequisite_one(one, env) for one in parts) or f"no delivery: {NO_DELIVERY}"
    dated = sorted({match.group(1) for one in parts if (match := re.fullmatch(r"daily-(\d{8})", one.get("delivery") or ""))})
    if not dated:
        return line
    today = (today or datetime.now(ZoneInfo("America/New_York"))).strftime("%Y%m%d")
    return f"{line} | today's folder ({today}): " + ("found" if today in dated else f"missing, the latest is {dated[-1]}")


def prerequisite_one(delivery: dict, env: dict) -> str:
    """Whether the delivery's captured folder is complete (it holds its receipts). A prerequisite check only looks that up: it reads no document and asks no store."""
    store = capture_folders.located(captures())
    return "capture folder found" if capture_folders.RECEIPTS in store.files(delivery["capture"]) else "capture folder missing"


def store_id(url: str) -> str:
    """Eight hex digits naming a store by its instance's address, so a state file can tell which store its lines belong
    to without showing the address. Any login and database of one instance give the same name; the host's case and the
    default port do not matter; a socket's directory (`?host=/dir`) is its host. A URL that names no host is an error: it
    would give distinct stores one name. (`localhost` and `127.0.0.1` are different names.)"""
    text = url.replace("postgresql+psycopg2", "postgresql")
    try:
        part = urlsplit(text)
        host, port = part.hostname, part.port
    except ValueError:  # an unescaped `/` or `:` in a password: read the address after the last `@`
        part = urlsplit("postgresql://" + text.split("@")[-1])
        host, port = part.hostname, part.port
    host = host or (parse_qs(part.query).get("host") or [""])[0]
    if not host:
        raise ValueError("The URL names no host: a store cannot be told from another")
    return hashlib.sha256(f"{host.lower()}:{port or 5432}".encode()).hexdigest()[:8]


def database_generation(url: str) -> str:
    """The creation identity of the database the URL names (its `pg_database` oid): a database made again after a reset has a
    new one, while the instance's address, and so the store's name, stays the same. Empty when it cannot be read; nothing
    about the connection is ever reported."""
    try:
        import psycopg2

        with contextlib.closing(psycopg2.connect(url.replace("postgresql+psycopg2", "postgresql"), connect_timeout=5)) as connection:
            with connection.cursor() as cursor:
                cursor.execute("select oid from pg_database where datname = current_database()")
                return str(cursor.fetchone()[0])
    except Exception:  # an unreadable store is no reason to touch a running load's file
        return ""


def in_database(url: str, database: str) -> str:
    """The same login on another database of the instance (a monitor reads each store database in turn)."""
    part = urlsplit(url)
    return urlunsplit(part._replace(path="/" + database))


def data_url(env: dict) -> str | None:
    """A duty file's data database URL with the plain driver, or None when the file names none. Its generation names the
    store in the state file."""
    from bezalel.database_connections import configured, store_url

    if not configured("mdm", env):
        return None
    return store_url("mdm", env).set(drivername="postgresql").render_as_string(hide_password=False)


STORE_MARKER = re.compile(r"chain store (\w+)(?: generation (\w+|\?))?$", re.M)
UNREAD = "?"  # a marker written while the generation could not be read; the next readable start learns it


def state_verdict(text: str, store: str, generation: str = "", adopt: bool = False) -> str:
    """What a state file's text is to this store, as a pure answer the run and `--status` share: "same" (written for this
    store; a marker that names no generation, or a generation not readable now, is not compared), "fresh" (no file), "adopted"
    (no marker, and the operator says it is this store's) or "set aside" (another store, another generation of this one, or lines
    and no marker)."""
    found = STORE_MARKER.findall(text)
    # A marker with no generation at all cannot show that this store was not
    # made again since, so it is trusted only while the generation cannot be read now. One marked UNREAD was written by a blip.
    if found and found[-1][0] == store and (not generation or found[-1][1] in (UNREAD, generation)):
        return "same"
    if not text:
        return "fresh"
    return "adopted" if adopt and not found else "set aside"


def ensure_store(state: Path, store: str, adopt: bool = False, generation: str = "") -> str:
    """Make the state file this store's (`state_verdict`), under a lock so lanes starting together do it once. A store is its
    instance's name and, when it can be read, its database's `generation`; a file is trusted only when it was written for both.
    A file whose marker names no generation learns it the next time it is readable, so a blip at creation never leaves a reset
    unseen. A file that is set aside is renamed, never deleted or overwritten, and its `done` lines never satisfy a wait this store
    has not earned; `adopt` keeps an unmarked file on the operator's word."""
    import fcntl

    stamp = (f"{datetime.now(ZoneInfo('America/New_York')):%m-%d %H:%M:%S} ET chain store {store}"
             f" generation {generation or UNREAD}\n")
    state.parent.mkdir(parents=True, exist_ok=True)

    def keep(suffix: str) -> None:
        target = state.with_name(f"{state.name}.{suffix}")
        number = 1
        while target.exists():  # a file set aside before is never overwritten
            number += 1
            target = state.with_name(f"{state.name}.{suffix}.{number}")
        state.rename(target)

    with state.with_name(state.name + ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        text = state.read_text() if state.exists() else ""  # read again under the lock: another lane may have done it
        found = STORE_MARKER.findall(text)
        verdict = state_verdict(text, store, generation, adopt)
        if verdict == "same":
            if generation and found[-1][1] == UNREAD:
                with state.open("a") as handle:  # appended, as the run's own lines are
                    handle.write(stamp)
            return "same"
        if verdict == "adopted":
            state.write_text(text + stamp)
            return "adopted"
        if text:
            if not found:
                suffix = "unmarked"
            elif found[-1][0] == store:
                suffix = f"{store}-{found[-1][1]}"  # this store, made again: its old generation
            else:
                suffix = found[-1][0]
            keep(suffix)
        state.write_text(stamp)
        return verdict


CLEARS_ITSELF = re.compile(r"deadline|deadlock|lock timeout|lock not available|could not obtain lock|could not connect|"
                           r"connection (?:timed out|refused|reset|closed)|server closed the connection|timed out", re.I)


NEVER_CLEARS = re.compile(r"contradictory publications|receipts\.jsonl")  # a capture is immutable: its unreadable receipts stay so


def cause_of(errors: str) -> str:
    """The error the attempt's kept errors end in most often, with how many times: one line where the log has hundreds."""
    raised = Counter(redact(line.strip())[:300] for line in errors.splitlines()
                     if re.match(r"\w+(?:Error|Exception|Conflict|Blocked|Stopped)\b", line))
    if not raised:
        return ""
    line, count = raised.most_common(1)[0]
    return f"{count} time{'s' if count != 1 else ''}: {line}"


def retry_is_pointless(previous: str, current: str, errors: str = "") -> bool:
    """A failure that comes back exactly as it was, with nothing moved (its bundle and counts are the same), is not one
    a retry can change. A window that ran out, a lock or deadlock, and a lost connection are not that: they clear when
    the other load ends or the connection returns, and the next attempt resumes where this one stopped. A refusal the
    same inputs always give (`errors`, the attempt's kept errors) stops at the first attempt: a retry only adds runs."""
    if NEVER_CLEARS.search(current) or NEVER_CLEARS.search(errors):
        return True
    return bool(previous) and previous == current and not CLEARS_ITSELF.search(current)


# A name that holds one of these words, and is no exception's own name (`KeyError: ...` stays readable).
SECRET_KEY = r"(?!\w*(?-i:Error|Exception)\b)\w*(?:password|passwd|secret|token|key|dsn|url|credential)\w*"
SERVER_HOSTS = r"(?:[\w-]+\.)+(?:snowflakecomputing\.com|snowflake\.app|amazonaws\.com|databricks\.com)"


def redact(text: str) -> str:
    """Hide database addresses (a URL, a `host=` or `'host':` value, a server a driver's message names in words, a hosted
    server's name, an IP address) and the value of any key whose name holds `password`, `secret`, `token`, `key`, `dsn`,
    `url` or `credential`. Pass a log line through here before keeping or sending it."""
    text = re.sub(r"(?:postgres(?:ql)?(?:\+\w+)?|https?)://\S+", "<addr>", text)
    text = re.sub(rf"(\b{SECRET_KEY}[\"']?\s*[=:]\s*)(?:'[^']*'|\"[^\"]*\"|\S+)", r"\1<hidden>", text, flags=re.I)
    text = re.sub(r"\b(host(?:addr)?)=\S+", r"\1=<hidden>", text)
    text = re.sub(r"([\"']host(?:name|addr)?[\"']\s*:\s*)(?:'[^']*'|\"[^\"]*\")", r"\1<hidden>", text)
    text = re.sub(r"\b(server at|host name|host)(\s+)\"[^\"]*\"(?:\s*\([^)]*\))?", r"\1\2<hidden>", text)
    text = re.sub(rf"\b{SERVER_HOSTS}\b", "<hidden>", text, flags=re.I)
    return re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<hidden>", text)


def errors_since(path: Path, start, source: str | None = None, target: str | None = None, runs: set[str] | None = None) -> str:
    """What was written to the shared error log after `start` (a position taken before the attempt: the log is rotated by
    size, and the position follows it across one rotation), addresses hidden, and, given a source and target, only
    the blocks of that subpipeline's own commands (a block opens with `$ <command> --source X --target Y`): the file is shared
    by every lane and every run, so another lane's errors in the same window are not this subpipeline's."""
    from bezalel.rules import error_log

    text = error_log.since(path, start)
    if source and target:
        wanted = re.compile(rf"--source {re.escape(source)} --target {re.escape(target)}( |$)")
        text = "".join(block for block in re.split(r"(?m)^(?=\$ )", text)
                       if wanted.search(block.split("\n", 1)[0]) and (not runs or capture_run_of(block.split("\n", 1)[0]) in (None, *runs)))
    return redact(text)


BEGINS = re.compile(r" ET load begins(?:: (.*))?$")


def this_load(lines: list[str]) -> tuple[int, set[str] | None]:
    """Where the last load began in the state file's lines, and the subpipelines it runs (None: every subpipeline; no begin: none)."""
    for i in range(len(lines) - 1, -1, -1):
        found = BEGINS.search(lines[i])
        if found:
            return i, (set(found.group(1).split(",")) if found.group(1) else None)
    return -1, set()


def done_subpipelines(state: Path, *, lines: list[str] | None = None) -> set[str]:
    """The subpipelines finished, read from the shared state file. A subpipeline this load runs is done only once this load finishes it
    (it may run again under a changed rule); one it does not run counts as done by any earlier load."""
    if lines is None:
        lines = state.read_text().splitlines() if state.exists() else []
    start, runs = this_load(lines)
    done = set()
    for i, line in enumerate(lines):
        found = re.search(r" ET (\S+) done:", line)
        if found and (i > start or (runs is not None and found.group(1) not in runs)):
            done.add(found.group(1))
    return done


LOAD_BEGINS = "load begins"


def begin_load(state: Path, named: list[str] | None = None) -> None:
    """Mark where this load begins in the shared state file, with the subpipelines it runs (none named: every subpipeline). A failure
    before it belongs to an earlier load, and so does a subpipeline done before it that this load runs again."""
    note(f"{LOAD_BEGINS}: {','.join(named)}" if named else LOAD_BEGINS, state)


LANE_SLOTS = 40  # the iterations a Step Functions inline map runs at once: the most lanes a load can open


def lane_names(subpipelines: list[dict], named: list[str] | None = None, prerequisites: bool = False) -> list[str]:
    """The slots of a load, by number: one for each subpipeline it names (else for every one), up to `LANE_SLOTS`. A slot costs nothing
    until its lane opens (`another_lane`). A prerequisite check takes nothing from a queue: it has as many as the machine has cores."""
    slots = min(LANE_SLOTS, len(set(named)) if named else len(subpipelines))
    return [str(number) for number in range(1, (min(slots, os.cpu_count() or 1) if prerequisites else slots) + 1)]


def another_lane(subpipelines: list[dict], state: Path, opened: set[str], lane: str) -> bool | None:
    """Whether this slot opens its lane now, beside those `opened`: True when a ready subpipeline waits and no open lane is idle, None
    when no subpipeline is left to take. An idle lane is one whose subpipeline the machine or the store has no room for yet (`admit`), so
    the lanes follow the room as it is, all through the load, and at most one waits. A paused lane is not opened, nor counted idle.
    With none open, one opens whatever is ready: a lane records what a drain or a failure leaves."""
    pending, chosen, running, stuck = queue(subpipelines, state)
    limits = load_limits.applied(state)
    paused = set() if limits.get("drain") else set(limits.get("paused_lanes", ()))
    if not pending and not stuck:
        return None
    if lane in paused:
        return False
    at_work = {holder for name, holder in taken_by(state).items() if name in running}
    return not opened or bool(chosen) and not opened - paused - at_work


def taken_by(state: Path, *, lines: list[str] | None = None) -> dict[str, str]:
    """The lane of each subpipeline a lane of this load holds or has finished: taken, and not given back."""
    if lines is None:
        lines = state.read_text().splitlines() if state.exists() else []
    held: dict[str, str] = {}
    for line in lines[this_load(lines)[0] + 1:]:
        if found := re.search(r" ET (\S+) (taken|given back) by lane (\S+)$", line):
            if found.group(2) == "taken":
                held[found.group(1)] = found.group(3)
            else:
                held.pop(found.group(1), None)
    return held


def queue(subpipelines: list[dict], state: Path) -> tuple[dict[str, dict], list[str], set[str], set[str]]:
    """This load's subpipelines no lane has taken (by name), those of them ready in the order to take them, the subpipelines under way and
    the subpipelines stopped by a failure they wait on. Only the subpipelines the load names count: no lane takes another."""
    lines = state.read_text().splitlines() if state.exists() else []
    named = this_load(lines)[1]
    done, failed, held = done_subpipelines(state), failed_subpipelines(state), set(taken_by(state))
    mine = [subpipeline for subpipeline in subpipelines if not named or subpipeline["name"] in named]
    stuck = blocked(subpipelines, failed) & {subpipeline["name"] for subpipeline in mine}
    pending = {subpipeline["name"]: subpipeline for subpipeline in mine if subpipeline["name"] not in done | failed | held | stuck}
    running = held - done - failed
    own = [subpipeline for subpipeline in subpipelines if subpipeline["name"] in running]
    chosen = ready(subpipelines, done, running, failed, len(subpipelines), external_loads(own), among=set(pending))
    return pending, chosen, running, stuck - done - failed - held


def take(subpipelines: list[dict], state: Path, lane: str, admitted=None) -> tuple[dict | None, bool]:
    """The subpipeline a free lane takes now, marked as its own, and whether any subpipeline is still to be taken. One lane takes at a time.
    With `admitted` (the workers a subpipeline is admitted with now, 0 when it cannot run), a lane takes the first ready subpipeline
    that runs at once, with those workers as `granted`; none behind a priority 1 subpipeline that cannot, so it gets the room first.
    Every subpipeline whose waits are done is ready, the file's `priority` first, then the longest chain (`ready`). A subpipeline that waits
    on a failed one is recorded as stopped; a draining load records every subpipeline not taken; a paused lane takes nothing, and none does
    while as many subpipelines run as a stated `lanes` allows."""
    with state.with_name(state.name + ".lanes.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pending, chosen, running, stuck = queue(subpipelines, state)
        failed = failed_subpipelines(state)
        for subpipeline in subpipelines:
            if subpipeline["name"] in stuck:
                by = sorted(set(subpipeline.get("waits_for") or []) & (failed | stuck))
                note(f"{subpipeline['name']} stopped: blocked by {', '.join(by)}", state)
        limits = load_limits.applied(state)
        if limits.get("drain"):
            for name in pending:
                note(f"{name} stopped: not started, the load is draining", state)
            return None, False
        if lane in limits.get("paused_lanes", ()) or not chosen or len(running) >= limits.get("lanes", LANE_SLOTS):
            return None, bool(pending)
        for name in chosen:
            granted = admitted(pending[name]) if admitted else None
            if granted != 0:
                note(f"{name} taken by lane {lane}", state)
                return {**pending[name], "lane": lane, "granted": granted}, True
            if pending[name].get("priority", 3) == 1:
                break
        return None, True  # nothing can run now: this lane looks again


def lane_share(subpipelines: list[dict], state: Path) -> int:
    """The most workers a subpipeline below priority 1 starts with so that every lane with a subpipeline to run has one: the workers the
    load carries over the lanes at work or with a ready subpipeline. As the ready subpipelines run out, a later start gets more, up to its
    own."""
    _, chosen, running, _ = queue(subpipelines, state)
    at_work = min(load_limits.applied(state).get("lanes", LANE_SLOTS), len(running) + len(chosen))
    return max(1, carried(subpipelines)[0] // max(1, at_work))


def run_lane(subpipelines: list[dict], env: dict, state: Path, lane: str, sleep=time.sleep, poll: int = GATE_POLL_SECONDS,
             beside: bool = True) -> bool:
    """Take ready subpipeline after ready subpipeline, each through its attempts, until none is left to take. A failed subpipeline stops only the
    subpipelines that wait on it: the lane goes on with the others, and ends unsuccessfully. A subpipeline its paused lane had not started
    is given back for another lane. With lanes `beside` it, a subpipeline below priority 1 starts with its share of the workers; a
    priority 1 subpipeline, on the longest chain, starts with its own."""
    succeeded = True

    def share_of(subpipeline: dict):
        return (lambda: lane_share(subpipelines, state)) if beside and subpipeline.get("priority", 3) != 1 else None

    def admitted(subpipeline: dict) -> int:
        return admit_for(subpipeline, state, wanted(subpipeline, state, share_of(subpipeline)), wait=False)

    while True:
        subpipeline, more = take(subpipelines, state, lane, admitted=admitted)
        if subpipeline is None:
            if not more:
                return succeeded and not load_limits.applied(state).get("drain")
            sleep(poll)
            continue
        try:
            ended = run_attempts(subpipeline, env, state, share=share_of(subpipeline), give_back=True, granted=subpipeline.get("granted"))
        except BaseException:  # the lane broke: record the subpipeline it held, so no subpipeline waits on it
            if subpipeline["name"] not in done_subpipelines(state):
                note(f"{subpipeline['name']} stopped: not done, lane {lane} broke", state)
            raise
        if ended is None:
            note(f"{subpipeline['name']} given back by lane {lane}", state)
            sleep(poll)
            continue
        succeeded = ended and succeeded


def mark_lane_stopped(subpipelines: list[dict], state: Path, lane: str) -> None:
    """Record the subpipeline a lane took and did not finish as stopped: its process ended without saying so (a signal, a lost
    container), and a subpipeline waiting on it must stop, not wait."""
    done = done_subpipelines(state) | failed_subpipelines(state)
    for name, holder in taken_by(state).items():
        if holder == lane and name not in done:
            note(f"{name} stopped: not done, its lane's process ended", state)


def with_waits(subpipelines: list[dict], named: list[str]) -> list[str]:
    """The named subpipelines and every subpipeline they wait for, each after what it waits for: the subpipelines an execution must name so none
    waits for what cannot come (a named subpipeline runs alone, in the given order). A name that is no subpipeline stays, for `wait_problems`."""
    by_name = {subpipeline["name"]: subpipeline for subpipeline in subpipelines}
    order: list[str] = []

    def add(name: str) -> None:
        if name in order:
            return
        for need in by_name.get(name, {}).get("waits_for") or []:
            add(need)
        order.append(name)

    for name in named:
        add(name)
    return order


def wait_problems(subpipelines: list[dict], named: list[str] | None = None, done: set[str] = frozenset()) -> list[str]:
    """Every wait that could never end, before any subpipeline runs: a needed subpipeline that does not exist; subpipelines that wait on each
    other; and, for named subpipelines run in order, a needed subpipeline neither done nor earlier in the run. Empty when every wait can end."""
    by_name = {subpipeline["name"]: subpipeline for subpipeline in subpipelines}
    problems = [f"{subpipeline['name']} needs {need}: no such subpipeline" for subpipeline in subpipelines
                for need in subpipeline.get("waits_for") or [] if need not in by_name]
    if problems:
        return problems
    if named is not None:
        earlier = set(done)
        for name in named:  # a named subpipeline runs alone, in the given order
            if name not in by_name:
                problems.append(f"{name}: no such subpipeline")
                continue
            problems += [f"{name} needs {need}: not done, and not before it in this run"
                         for need in by_name[name].get("waits_for") or [] if need not in earlier]
            earlier.add(name)
        return problems
    follows, finished = needs(subpipelines), set(done)
    while True:  # a subpipeline moves once its waits are done
        moved = {name for name, before in follows.items() if name not in finished and before <= finished}
        if not moved:
            break
        finished |= moved
    stuck = sorted(set(follows) - finished)
    return [f"the subpipelines cannot finish: {', '.join(stuck)} wait on each other"] if stuck else []


def missing_periods(subpipelines: list[dict], named: list[str] | None) -> list[dict]:
    """The due periods the captures place lacks, of each family whose dated folders an input of this load takes."""
    from bezalel.rules import files

    sources = files.sources_root(RULES)
    read = set()
    for each in subpipelines:
        if "source" in each and (not named or each["name"] in named):
            path = sources / each["source"] / "inputs.yaml"
            held = (files.load(path).get("inputs") or {}) if path.is_file() else {}
            read |= {held[name].get("folders") or held[name]["folder"] for name in input_names(each, held)}
    stated = {family: stated for family, stated in capture_coverage.families(sources).items()
              if any(fnmatch.fnmatchcase(taken, f"{family}/{stated['folders']}") for taken in read)} if read else {}
    return capture_coverage.missing(captures(), stated, datetime.now(timezone.utc)) if stated else []


def shared_ranks(subpipelines: list[dict]) -> list[str]:
    """Each two deliveries of one subpipeline that share a revision: the store refuses the second where their records differ."""
    problems = []
    for subpipeline in subpipelines:
        seen = {}
        for one in subpipeline.get("deliveries", ()):
            if "revision" in one and seen.setdefault(one["revision"], one["delivery"]) != one["delivery"]:
                problems.append(f"{subpipeline['name']}: {seen[one['revision']]} and {one['delivery']} share revision {one['revision']}: "
                                "for filings state `day_ranks_from` in the source's inputs.yaml, else capture one of them again")
    return problems


def period_named(delivery: str) -> str | None:
    """The quarter or month a delivery's name holds, as its last month (yyyymm); None for any other name."""
    if quarter := re.search(r"(?<!\d)(\d{4})q([1-4])(?!\d)", delivery):
        return f"{quarter[1]}{int(quarter[2]) * 3:02d}"
    month = re.search(r"(?<!\d)(\d{4})-?(0[1-9]|1[0-2])(?!-?\d)", delivery)
    return month and month[1] + month[2]


def out_of_order(subpipelines: list[dict]) -> list[str]:
    """Each quarter or month that would not rank above every older one: the older period's values would replace the newer's. A delivery
    that states no revision takes its file's date, which is below every rank a capture states. A day is no period here: a day of filings
    ranks by `day_ranks_from`, and any other day's file holds its subject as it stood when captured."""
    problems = {}
    for subpipeline in subpipelines:
        held: dict[str, list] = {}
        for one in subpipeline.get("deliveries", ()):
            if period := period_named(one["delivery"]):
                held.setdefault(period, []).append((one.get("revision"), one["delivery"]))
        top, older = None, None  # the highest rank of every older period, and the delivery that holds it
        for period in sorted(held):
            for rank, newer in held[period]:
                if top is not None and (rank is None or rank <= top):
                    problems[f"{subpipeline['source']}: {newer} would rank below {older}, an older period, and lose its values to it: "
                             "state its `revision` in the source's inputs.yaml, between its neighbours' ranks"] = None
            top, older = max([(top, older), *held[period]], key=lambda one: -1 if one[0] is None else one[0])
    return list(problems)


def unreadable(subpipelines: list[dict]) -> list[str]:
    """Each captured document of these subpipelines their source cannot read, with what to do. A folder read whole is remembered for its
    source as soon as it passes (`captures-read.json`), under the loader version, rules and receipts it was read with, so it is read once.
    Captures in S3 are not read here, and that is said."""
    import readiness
    from bezalel.mdm import raw_capture
    from bezalel.rules import files, loading

    if captures().startswith("s3://"):
        print("captured documents not read before the load: they are in S3", flush=True)
        return []
    remembered = LOGS / "captures-read.json"
    try:
        passed = json.loads(remembered.read_text())
    except (OSError, ValueError):  # none yet, or cut short: every folder is read again
        passed = {}
    due, problems = {}, []
    for source, folder in sorted({(one["source"], delivery["capture"]) for one in subpipelines for delivery in one.get("deliveries", ())}):
        rules, path = files.source(source), Path(captures()) / folder
        if capture_reads.unchecked(rules):
            continue
        try:
            receipts = raw_capture.receipts(path)[1]
        except (OSError, ValueError, KeyError) as error:
            problems.append(f"{folder}: its receipts cannot be read ({type(error).__name__}). Capture it again")
            continue
        read_with = [readiness.image_commit(ROOT), rules, loading.set_aside(source), receipts]
        mark = hashlib.sha256(json.dumps(read_with, sort_keys=True, default=str).encode()).hexdigest()
        if passed.get(f"{source} {folder}") != mark:
            due[source, folder] = (path, receipts, mark)
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        reads = [pool.submit(capture_reads.refused, source, path) for (source, _), (path, *_) in due.items()]
        for ((source, folder), (_, receipts, mark)), read in zip(due.items(), reads):
            found = read.result()
            problems += [f"{folder}/{key}: {why}. Capture its date again; if the provider gives the same bytes, state in {source}/inputs.yaml "
                         f"set_aside: {{{receipts[key]}: {why}}}" for key, why in found]
            if not found:
                passed[f"{source} {folder}"] = mark
                remembered.with_suffix(".new").write_text(json.dumps(passed, indent=1, sort_keys=True))
                remembered.with_suffix(".new").replace(remembered)
    if due:
        print(f"captured folders read before the load: {len(due)}, with {len(problems)} problem(s)", flush=True)
    return problems


def begin(subpipelines: list[dict], state: Path, named: list[str] | None = None, prerequisites: bool = False) -> int:
    """Before a load's first subpipeline: refuse it when a wait could never end, or when a capture it takes would stop it half way, else
    mark its start (a prerequisite check marks nothing)."""
    problems = wait_problems(subpipelines, named, done_subpipelines(state))
    if problems:
        print("Not started: a subpipeline would wait for what cannot come: " + "; ".join(problems), file=sys.stderr)
        return 2
    missing = capture_coverage.told(missing_periods(subpipelines, named))
    for each in missing:
        if each["ticket"]:
            print(f"Not captured, in {each['ticket']}: {each['folders']} {each['periods']}")
    if untold := [f"{each['folders']} {each['periods']}" for each in missing if not each["ticket"]]:
        print("Not started: due periods are not captured. Capture them, or name the ticket that holds them in the source's capture.yaml: "
              + "; ".join(untold), file=sys.stderr)
        return 2
    taken = [one for one in subpipelines if named is None or one["name"] in named]
    if problems := shared_ranks(taken) + out_of_order(taken) + unreadable(taken):
        print("Not started: the captures are not ready to load:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 2
    if not prerequisites:
        begin_load(state, named)
    return 0


def load_complete(text: str) -> bool:
    """The load has finished: a `chain done` line follows its last `load begins` line in the state file."""
    lines = text.splitlines()
    return any(line.endswith(" ET chain done") for line in lines[this_load(lines)[0] + 1:])


def failed_subpipelines(state: Path, *, lines: list[str] | None = None) -> set[str]:
    """The subpipelines this load gave up on: a subpipeline-level `stopped:` line (not an attempt's) with no later attempt or finish,
    after the last `load begins` line."""
    if lines is None:
        lines = state.read_text().splitlines() if state.exists() else []
    last: dict[str, str] = {}
    for line in lines[this_load(lines)[0] + 1:]:
        found = re.search(r" ET (\S+) (?:attempt \d+ start|done:|stopped: )", line)
        if found:
            last[found.group(1)] = "stopped" if " stopped: " in line else "other"
    return {name for name, event in last.items() if event == "stopped"}


def wait_for(subpipeline: dict, state: Path, poll: int = 30, others_run: bool = True) -> set[str]:
    """Hold a subpipeline until the subpipelines it waits for are done, and until no other load of its target is running
    (two loads of one source and target at once write the same outputs). Returns the needed subpipelines that failed: then the
    subpipeline stops at once, recorded as failed so the subpipelines that need it stop too, and never waits on work that cannot come.
    A subpipeline run alone (`others_run` false) has no other lane to wait on: a needed subpipeline not done blocks it at once."""
    needed = set(subpipeline.get("waits_for") or [])
    if needed - done_subpipelines(state) and others_run:
        note(f"{subpipeline['name']} waits for {', '.join(sorted(needed - done_subpipelines(state)))}", state)
    while needed - done_subpipelines(state):
        blocked = needed & failed_subpipelines(state) if others_run else needed - done_subpipelines(state)
        if blocked:
            why = ("not started, the load is draining" if load_limits.applied(state).get("drain")
                   else f"blocked by {', '.join(sorted(blocked))}")
            note(f"{subpipeline['name']} stopped: {why}", state)
            return blocked
        time.sleep(poll)
    pattern = f"bezalel load .*--source {re.escape(subpipeline['source'])} --target {re.escape(subpipeline['target'])}( |$)"
    if subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode == 0:
        note(f"{subpipeline['name']} waits for another load of its source and target to end", state)
        while subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode == 0:
            time.sleep(poll)
    return set()


CATALOG_KEYS = ("OPENMETADATA_URL", "OPENMETADATA_TOKEN")


def last_run_id(text: str) -> str | None:
    """The Bookkeeping run a subpipeline completed last, from its log: the catalog's status is that of the latest run."""
    found = re.findall(r"^\s+run ([0-9a-f-]{36}) complete", text, re.M)
    return found[-1] if found else None


def catalog_env_file(environ: dict, home: Path, root: Path) -> Path:
    """Where the catalog's address and token are kept, first that exists: the file `OPENMETADATA_ENV_FILE` names, the private
    folder outside every checkout (`openmetadata.env` in the configuration folder, `bezalel.config_home`), then the checkout's own `.env`."""
    named = environ.get("OPENMETADATA_ENV_FILE")
    for path in ([Path(named)] if named else []) + [config_home(home, environ) / "openmetadata.env", root / ".env"]:
        if path.exists():
            return path
    return root / ".env"


def catalog_env(path: Path) -> dict[str, str]:
    """Only the catalog's address and token, from the private env file, and only when both are there: nothing else the
    file holds (a login, a password) reaches the command, and no half-set pair does."""
    if not path.exists():
        return {}
    found = {}
    for line in path.read_text().splitlines():  # only the two keys are read: another line, however odd, is never parsed
        match = re.match(rf"^(?:export\s+)?({'|'.join(CATALOG_KEYS)})=(.*)$", line.strip())
        if match:
            try:
                value = shlex.split(match.group(2))
            except ValueError:
                continue
            found[match.group(1)] = value[0] if value else ""
    return {key: found[key] for key in CATALOG_KEYS} if all(found.get(key) for key in CATALOG_KEYS) else {}


def catalog_outcome(answer: str, error: str = "") -> str:
    """What `rules catalog status` answered (its JSON report on stdout), in a few words: confirmed as the status it read back,
    or not published and why. Never raises."""
    try:
        body = json.JSONDecoder().raw_decode(answer[answer.index("{"):])[0] if "{" in answer else None  # the first whole object
    except ValueError:
        body = None
    if not isinstance(body, dict):
        lines = [line.strip() for line in redact(error).splitlines() if line.strip()]
        return f"not published: no readable answer ({lines[-1][:120]})" if lines else "not published: no readable answer"
    if body.get("ok"):
        return f"confirmed as {(body.get('pipeline_status') or {}).get('execution_status', 'its status')}"
    return f"not published: {redact(str(body.get('cause') or 'no cause given'))[:120]}"


def subpipeline_run_id(subpipeline_name: str) -> str | None:
    """The Bookkeeping run to publish for a subpipeline: its last completed run, from its log or, when its last process found
    everything already loaded and ran none, from the newest earlier one's: a moved process (`.attempt-<n>.move-<m>`) or an
    earlier attempt (`.attempt-<n>`, the last process of that attempt, after its moves)."""
    log = LOGS / f"chain-{RUN}-{subpipeline_name}.log"
    numbered = [((int(found.group(1)), int(found.group(2)) if found.group(2) else float("inf")), p)
                for p in log.parent.glob(log.name + ".attempt-*")
                if (found := re.search(r"\.attempt-(\d+)(?:\.move-(\d+))?$", p.name))]
    attempts = [p for _, p in sorted(numbered, key=lambda pair: pair[0], reverse=True)]  # `.attempt-1.errors` is no process's log
    for path in [log, *attempts]:
        if path.exists() and (run := last_run_id(path.read_text())):
            return run
    return None


def run_catalog_status(command: list[str], env: dict, timeout: int = 60) -> tuple[str, str]:
    """Run a command and return its stdout and stderr, cut off at `timeout` seconds with its whole process group: a catalog
    that hangs must not stall the lane or leave a process calling it."""
    child = subprocess.Popen(command, env=env, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             start_new_session=True)
    try:
        return child.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(child.pid, signal.SIGKILL)
        child.communicate()  # reaped, so the killed command leaves no zombie
        return "", "the command did not answer in time"


SAFE_BASE = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "UV_CACHE_DIR", "UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV",
             "BOOKKEEPING_ARTIFACT_MAP")  # the last says where a hosted run's documents are kept: a place, no secret


def status_env(base: dict, worker: dict, catalog: dict) -> dict:
    """The environment of `rules catalog status`: a short allowlist of the process's own (a path, a home), the Bookkeeping
    login it reads the run with, and the catalog's address and token. No other login, key or password reaches it."""
    from bezalel.database_connections import url_variable

    given = {key: base[key] for key in SAFE_BASE if key in base}
    for name in {url_variable("bookkeeping"), url_variable("mdm")}:
        if worker.get(name):
            given[name] = worker[name]
    return {**given, **catalog}


def latest_run(rows: list[dict], source: str, target: str) -> str | None:
    """The newest completed Bookkeeping run of a source and target, from Bookkeeping's own run rows."""
    done = [row for row in rows if row.get("name") == source and row.get("target") == target
            and row.get("state") == "complete" and row.get("completed_at")]
    return max(done, key=lambda row: row["completed_at"])["run_id"] if done else None


_RUNS: list[dict] | None = None
RUNS_LIMIT = 1000  # `bookkeeping runs` refuses a larger page


def runs_may_be_cut(rows: list[dict]) -> bool:
    """A full page may have more runs behind it (newest first): the oldest subpipelines' runs could be missing."""
    return len(rows) >= RUNS_LIMIT


def bookkeeping_runs(fresh: bool = False) -> list[dict]:
    """Bookkeeping's run rows (`bookkeeping runs`), read once and kept for the process: the authority on which run is a subpipeline's,
    where its logs name none (a subpipeline the lanes re-ran logged only `already loaded`). `fresh` reads them again."""
    global _RUNS
    if _RUNS is None or fresh:
        answer, _ = run_catalog_status([*ENGINE, "bookkeeping", "runs", "--limit", str(RUNS_LIMIT)],
                                       status_env(os.environ, worker_env(), {}), timeout=300)
        try:
            _RUNS = json.JSONDecoder().raw_decode(answer[answer.index("["):])[0] if "[" in answer else []
        except ValueError:
            _RUNS = []
    return _RUNS


def run_to_publish(subpipeline: dict) -> str | None:
    """A subpipeline's run for the catalog: the last one its logs completed, else Bookkeeping's latest for its source and target."""
    return subpipeline_run_id(subpipeline["name"]) or latest_run(bookkeeping_runs(), subpipeline["source"], subpipeline["target"])


def publish_catalog_status(subpipeline: dict) -> str:
    """Publish a finished subpipeline's latest Bookkeeping run as its target Pipeline's status in the catalog
    (`rules catalog status --bookkeeping-run`), when the catalog's address and token are configured."""
    run = run_to_publish(subpipeline)
    env = catalog_env(catalog_env_file(os.environ, Path.home(), ROOT))
    if not run:
        return "not published: the subpipeline completed no run of its own"
    if not env:
        return "not published: no catalog address and token configured"
    answer, error = run_catalog_status(
        [*ENGINE, "rules", "catalog", "status", "--bookkeeping-run", run, "--root", str(RULES)],
        status_env(os.environ, worker_env(), env))
    return catalog_outcome(answer, error)


QUALITY_TIMEOUT = 900  # `rules catalog publish` reconciles the whole catalog plan and reads every result back


def publish_catalog_quality(subpipeline: dict) -> str:
    """Publish a finished subpipeline's quality results to the catalog (`rules catalog publish --bookkeeping-run`: the verified receipts
    of that Bookkeeping run, one result per case and load), when the catalog's address and token are configured."""
    run = run_to_publish(subpipeline)
    env = catalog_env(catalog_env_file(os.environ, Path.home(), ROOT))
    if not run:
        return "not published: the subpipeline completed no run of its own"
    if not env:
        return "not published: no catalog address and token configured"
    answer, error = run_catalog_status(
        [*ENGINE, "rules", "catalog", "publish", "--bookkeeping-run", run, "--root", str(RULES)],
        status_env(os.environ, worker_env(), env), timeout=QUALITY_TIMEOUT)
    outcome = catalog_outcome(answer, error)
    return "quality results confirmed" if outcome.startswith("confirmed") else outcome


def tell_catalog(subpipeline: dict, state: Path) -> str:
    """Publish a subpipeline's quality results and status and note each outcome; the status outcome is returned. What cannot be
    published is a note, never a failed load: the catalog describes the load and never decides it. A subpipeline's status is
    published whether or not its quality results were."""
    for what, publish in (("quality", publish_catalog_quality), ("status", publish_catalog_status)):
        try:
            outcome = publish(subpipeline)
        except Exception as error:  # noqa: BLE001  whatever went wrong, the subpipeline stays done
            outcome = f"not published: {type(error).__name__}"
        note(f"{subpipeline['name']} catalog {what}: {outcome}", state)
    return outcome


def catch_up(subpipelines: list[dict], state: Path) -> dict[str, str | None]:
    """Publish the status of every subpipeline already done, from the subpipeline's own log (a subpipeline done before the catalog was configured,
    or while it was unreachable). None for a subpipeline not done; a subpipeline with no run in any attempt's log is not published."""
    done, outcomes = done_subpipelines(state), {}
    for subpipeline in subpipelines:
        if subpipeline["name"] not in done:
            outcomes[subpipeline["name"]] = None
            continue
        outcomes[subpipeline["name"]] = tell_catalog(subpipeline, state)
    return outcomes


def run_deliveries(subpipeline: dict, env: dict, log: Path) -> tuple[int, str]:
    """Load every delivery of the subpipeline in order into one log, up to the first that does not finish; its exit code and the log's
    text. One an earlier attempt loaded is a short call that finds it done."""
    code = 0
    try:
        parts = loads(subpipeline)
    except ValueError as refused:  # a named document no folder lists
        log.write_text(f"Load stopped: {refused}\n")
        return 1, log.read_text()
    log.write_text("" if parts else f"Done: 0 documents loaded, 0 already loaded before: {NO_DELIVERY}\n")
    for number, one in enumerate(parts, 1):
        if len(parts) > 1:
            with log.open("a") as handle:
                handle.write(f"Input {number}/{len(parts)}: {one['delivery']}\n")
        code = run(["load", *arguments(one)], env, log, append=True)
        if code or "Load stopped" in log.read_text():
            break
    return code, log.read_text()


def done_line(text: str) -> str:
    """A subpipeline's `Done:` line: its one delivery's, or the documents of all its deliveries together."""
    found = re.findall(r"^Done: (\d+) documents loaded, (\d+) already loaded before", text, re.M)
    if len(found) > 1:
        return (f"Done: {sum(int(new) for new, _ in found)} documents loaded, {sum(int(old) for _, old in found)} already loaded "
                f"before, in {len(found)} deliveries")
    lines = [line for line in text.splitlines() if line.startswith("Done: ")]
    return lines[-1][:200] if lines else ""


BUNDLE_LINE = re.compile(r"^Bundle (\d+)/\d+: (?:all (\d+) documents already loaded|(\d+) of (\d+) documents to load)$")


def attempt_done_line(moved: list[str], text: str) -> str:
    """The `Done:` line of an attempt whose process was moved (restarted with other workers) before the last one finished.
    Each bundle counts as its first report in the attempt says, the state the attempt found it in: a later process finds
    the bundles an earlier one loaded "already loaded", which were this attempt's work. Without bundle lines, the last
    process's own line."""
    first, parts = {}, 1
    for process in [*moved, text]:
        part = 1
        for line in process.splitlines():
            if found := re.match(r"^Input (\d+)/(\d+): ", line):
                part, parts = int(found[1]), max(parts, int(found[2]))
            elif found := BUNDLE_LINE.match(line):
                old, new, of = found[2], found[3], found[4]
                first.setdefault((part, int(found[1])), (0, int(old)) if old else (int(new), int(of) - int(new)))
    if not moved or not first:
        return done_line(text)
    loaded, before = sum(new for new, _ in first.values()), sum(old for _, old in first.values())
    deliveries = f", in {parts} deliveries" if parts > 1 else ""
    return f"Done: {loaded} documents loaded, {before} already loaded before{deliveries}, over {len(moved) + 1} processes (moved)"


ENDED_BY_SIGNAL = (-signal.SIGTERM, 128 + signal.SIGTERM)  # as a child of this process, or through a shell or launcher


def held_back(subpipeline: dict, state: Path) -> bool:
    limits = load_limits.applied(state)
    return bool(limits.get("drain")) or subpipeline.get("lane") in limits.get("paused_lanes", ())


def paused(subpipeline: dict, state: Path) -> bool:
    """The subpipeline's lane is paused and the load is not draining."""
    limits = load_limits.applied(state)
    return not limits.get("drain") and subpipeline.get("lane") in limits.get("paused_lanes", ())


def may_start(subpipeline: dict, state: Path, sleep=time.sleep, poll: int = GATE_POLL_SECONDS) -> bool:
    """Wait while the subpipeline's lane is paused. False when the load drains: the subpipeline does not start."""
    said = False
    while held_back(subpipeline, state):
        if load_limits.applied(state).get("drain"):
            note(f"{subpipeline['name']} stopped: not started, the load is draining", state)
            return False
        if not said:
            note(f"{subpipeline['name']} waits: lane {subpipeline.get('lane')} is paused", state)
            said = True
        sleep(poll)
    return True


def wanted(subpipeline: dict, state: Path, share) -> int:
    """The workers a subpipeline asks for now: its stated count, else its own, held to the lane's share when it shares a lane."""
    want = stated_count(load_limits.applied(state), subpipeline)
    if not want:  # a subpipeline of one document is never moved, so it starts with all its own
        want = min(subpipeline["workers"], share()) if share and not subpipeline.get("one_document") else subpipeline["workers"]
    return want


def admit_for(subpipeline: dict, state: Path, want: int, *, had: int | None = None, fresh: bool = True, wait: bool = True) -> int:
    """The admission of a subpipeline (`admit`), with the store, the reserved peaks and the holds of its own state. `wait=False` answers
    at once: 0 means it cannot run now."""
    jobs = load_jobs()
    peaked = [one for one in jobs if "peak_gb" in one]  # the subpipelines whose unreached peak this one's admission leaves out
    name = subpipeline["name"]
    return admit(want, subpipeline.get("worker_gb", WORKER_GB), gate_path(state), say=lambda text: note(f"{name} {text}", state),
                 base=subpipeline["workers"], had=had,
                 held_back=(lambda: held_back(subpipeline, state)) if fresh else lambda: False,
                 store=lambda: store_left(charges=session_charges(state, jobs, last_starts(state.read_text(), clock().year)),
                                          urgent=subpipeline.get("priority", 3) == 1),
                 one_document=subpipeline.get("one_document", False), peak_gb=subpipeline.get("peak_gb", 0.0),
                 urgent=subpipeline.get("priority", 3) == 1, ahead=lambda: urgent_waiting(gate_path(state)),
                 reserved=(lambda: unreached_peaks(peaked, process_listing(), besides=name)) if peaked else lambda: 0.0,
                 wait=wait)


def run_attempts(subpipeline: dict, env: dict, state: Path, others_run: bool = True, share=None, give_back: bool = False, granted: int | None = None) -> bool | None:
    name, log = subpipeline["name"], LOGS / f"chain-{RUN}-{subpipeline['name']}.log"
    if wait_for(subpipeline, state, others_run=others_run):
        return False
    from bezalel.rules import error_log

    errors, offset, previous = STORES / "load-errors.log", (0, 0), ""
    attempt, asked_for, attempt_peak, ceiling = 1, None, 0.0, None  # the peak of every load of this attempt, moves included
    moved = []  # the output of this attempt's processes that a move ended, kept as `<log>.attempt-<n>.move-<m>`
    while attempt <= subpipeline["attempts"]:
        fresh = attempt == 1 and not moved  # a pause or a drain holds back a subpipeline that has not started, never one under way
        if fresh and give_back and paused(subpipeline, state):
            return None  # not started: its lane is paused, so another takes it
        if fresh and not may_start(subpipeline, state):
            return False
        want = asked_for or wanted(subpipeline, state, share)
        if ceiling:  # an attempt was killed: the next starts with half the workers of that one
            want = min(want, ceiling)
        if granted is not None:  # the lane admitted it before it took it: its first attempt starts with those workers
            workers, granted = granted, None
        else:
            workers = admit_for(subpipeline, state, want, had=workers if asked_for else None, fresh=fresh)
        if not workers:
            continue
        asked_for = None
        note(f"{name} attempt {attempt} start" + (f" with {workers} of its {max(want, subpipeline['workers'])} workers" if workers != subpipeline["workers"] else ""), state)
        offset = error_log.position(errors)
        take_move(state, name)  # a request left for a load that had ended is not this one's
        with sampled_peak(subpipeline["source"], subpipeline["target"], runs_of(subpipeline)) as peak:
            code, text = run_deliveries({**subpipeline, "workers": workers}, {**env, "PGAPPNAME": application_name(name)}, log)
        attempt_peak = max(attempt_peak, peak[0])
        asked = take_move(state, name)
        sampled = f"; sampled peak {attempt_peak:.2f} GB" if attempt_peak else ""
        if code == 0 and "Load stopped" not in text:
            note(f"{name} done: {attempt_done_line(moved, text)}{sampled}", state)
            return True
        if asked and code in ENDED_BY_SIGNAL:  # moved, not failed: the same attempt goes on with other workers
            moved.append(text)
            log.rename(log.with_name(log.name + f".attempt-{attempt}.move-{len(moved)}"))
            asked_for = asked
            continue
        why = [line for line in text.splitlines() if re.search(r"stopped|did not finish|Error", line)]
        note(f"{name} attempt {attempt} stopped rc={code}: "
             f"{redact(why[-1])[:200] if why else ''}{sampled}", state)
        log.rename(log.with_name(log.name + f".attempt-{attempt}"))
        kept = errors_since(errors, offset, subpipeline["source"], subpipeline["target"], runs_of(subpipeline))
        if kept:
            log.with_name(log.name + f".attempt-{attempt}.errors").write_text(kept)
        current = why[-1] if why else ""
        if code in KILLED and workers > 1:  # the system ended it for memory: another attempt with half the workers can change that
            ceiling = workers // 2
            note(f"{name} was killed with {workers} workers: its next attempt starts with at most {ceiling}", state)
        elif retry_is_pointless(previous, current, kept):
            note(f"{name} stopped: a retry cannot change this failure; {cause_of(kept) or current[:200]} (its errors: "
                 f"{log.name}.attempt-{attempt}.errors)", state)
            return False
        previous = current
        attempt += 1
        attempt_peak, moved = 0.0, []
    note(out_of_attempts(name, subpipeline["attempts"]), state)
    return False


def out_of_attempts(name: str, attempts: int) -> str:
    """The note of a subpipeline that used every attempt: a `stopped:` line, so the subpipelines that need it stop instead of waiting."""
    return f"{name} stopped: did not finish in {attempts} attempts: the load stops here"


def run_only(subpipeline: dict, env: dict, state: Path) -> bool:
    """One named subpipeline, through its attempts: what it waits for must be done already."""
    try:
        return run_attempts(subpipeline, env, state, others_run=False)
    except BaseException:
        if subpipeline["name"] not in done_subpipelines(state):
            note(f"{subpipeline['name']} stopped: not done, its run broke", state)
        raise


def derive_workers(beside: int = 0) -> int:
    """The derive's workers: one for each derive worker's share of the memory free now, less a share for each of the `beside` builds running
    with it, one a core at most (a worker evaluates in its own process), one when the memory cannot be read."""
    free = free_gb()
    return 1 if free is None else max(1, min(int(free / DERIVE_WORKER_GB) - beside, os.cpu_count() or 1))


def load_runs(state: Path) -> tuple[list[str], list[str]]:
    """The Bookkeeping runs of this load, from Bookkeeping's own run rows: those of each subpipeline it started, completed
    since it began. With them, what the list cannot count: a run of the load not complete, a subpipeline with none, and
    runs beyond the list's page."""
    lines = state.read_text().splitlines() if state.exists() else []
    start, _ = this_load(lines)
    if start < 0:
        return [], ["no load has begun"]
    now = datetime.now(ZoneInfo("America/New_York"))
    began = datetime.strptime(f"{now.year}-{lines[start][:14]}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=now.tzinfo)
    if began > now:  # a load begun last year: a state line names no year
        began = began.replace(year=now.year - 1)

    def since(value) -> bool:
        at = datetime.fromisoformat(value) if value else None
        return at is not None and (at if at.tzinfo else at.replace(tzinfo=timezone.utc)) >= began

    started = {found.group(1) for line in lines[start + 1:] if (found := re.search(r" ET (\S+) attempt \d+ start", line))}
    chain = jobs_file()
    merged = ({**(chain.get("defaults") or {}), **one} for one in defined(chain))
    pairs = {one["name"]: (one.get("source"), one.get("target")) for one in merged if one["name"] in started}
    rows = bookkeeping_runs(fresh=True)
    mine = [row for row in rows if (row.get("name"), row.get("target")) in set(pairs.values())]
    runs = [row["run_id"] for row in mine if row.get("state") == "complete" and since(row.get("completed_at"))]
    said = []
    if sum(" ET load begins" in line for line in lines) > 1:
        said.append("runs completed before the load's last start are not counted")
    if open_runs := sum(row.get("state") != "complete" and since(row.get("created_at")) for row in mine):
        said.append(f"{open_runs} runs of this load not complete")
    ran = {(row["name"], row["target"]) for row in mine if row["run_id"] in runs}
    if none := sorted(name for name in started if pairs.get(name) not in ran):
        said.append(f"no run found for {', '.join(none)}")
    if not rows:
        said.append("Bookkeeping listed no run")
    elif runs_may_be_cut(rows) and since(rows[-1].get("created_at")):
        said.append(f"more than {RUNS_LIMIT:,} runs since the load began: the older ones are not counted")
    return runs, said


def quality_audit(env: dict, state: Path) -> int:
    """What this load's quality checks and the loaded silver tables say, by data quality dimension
    (`rules quality-audit`), in chain-<RUN>-quality.log. It reads only, and never fails the load."""
    try:
        runs, said = load_runs(state)
        for each in said:
            note(f"quality audit: {each}", state)
        if not runs:
            note("quality audit: no run to read", state)
            return 0
        log = LOGS / f"chain-{RUN}-quality.log"
        code = run(["rules", "quality-audit", *(part for run_id in runs for part in ("--bookkeeping-run", run_id))], env, log)
        with log.open("a") as report:  # what the runs read cannot count belongs beside the figures
            report.writelines(f"not counted: {each}\n" for each in said)
    except Exception as error:  # noqa: BLE001  the audit describes a load and never decides it
        code = 1
        note(f"quality audit: {type(error).__name__}", state)
    note(f"quality audit rc={code}: chain-{RUN}-quality.log", state)
    return code


def finish(env: dict, state: Path) -> bool:
    """After the loads, together: the derived tables (line items and measures) and the links tables with the master binding (a silver row finds its master by a join on it,
    so no id is filled). Each reads the stored records and writes tables of its own, so none waits for another.
    The load is done (`chain done`) only when every build exits 0; otherwise a `finish stopped:` line names the build that failed."""
    began = time.monotonic()
    builds = {"derived": ['silver', 'derive', '--workers', str(derive_workers(beside=1))],  # the links
              "links": ['silver', 'links']}

    def build(name: str) -> int:
        note(f"{name} start", state)
        code = run(builds[name], env, LOGS / f'chain-{RUN}-{name}.log')
        note(f"{name} rc={code}", state)
        return code

    with ThreadPoolExecutor(len(builds)) as pool:
        codes = dict(zip(builds, pool.map(build, builds)))
    quality_audit(env, state)
    note(f"finish took {(time.monotonic() - began) / 60:.1f} min", state)
    failed = [f"{name} rc={code}" for name, code in codes.items() if code]
    if failed:
        note(f"finish stopped: {', '.join(failed)}: the load is not done; its log is chain-{RUN}-<build>.log", state)
        return False
    note("chain done", state)
    return True


def main() -> int:
    global RUN
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for flag in ("list", "prerequisites", "finish"):
        parser.add_argument(f"--{flag}", action="store_true")
    parser.add_argument("--from", dest="start")
    parser.add_argument("--only")
    parser.add_argument("--force", action="store_true",
                        help="force publish: every load of this run ignores the Change Journal and processes every document of its source again")
    parser.add_argument("--lane")
    parser.add_argument("--documents", help="with --only or --lane: load only these files (names, comma-separated), each from the newest folder that lists it")
    parser.add_argument("--adopt-state", action="store_true",
                        help="keep a run state file that has done lines and no store marker, as this store's (otherwise it is set aside)")
    parser.add_argument("--catalog-status", action="store_true",
                        help="publish the catalog quality results and status of every subpipeline already done; needs the catalog configured")
    parser.add_argument("--clean-stopped", action="store_true",
                        help="once no load runs: release to clean.sh the bundles stopped loads left that no unfinished run in Bookkeeping reads")
    parser.add_argument("--run", default=RUN, help="run label for state and log selection (defaults to RUN, then fresh-v1)")
    parser.add_argument("--status", action="store_true",
                        help="one line a running subpipeline: progress, rate, processes, database writes and a verdict")
    parser.add_argument("--json", action="store_true", help="with --status: the same readings as one JSON document (counts, states and times only)")
    parser.add_argument("--workers", type=int, help="with --only: the subpipeline's workers, within the capacity's range, instead of the load jobs file's")
    parser.add_argument("--capacity", default="local",
                        help="the compute: local (this machine, measured) or a profile of the load jobs file (aws-small, aws-medium, aws-large)")
    parser.add_argument("--connections", type=int, default=250,
                        help="with --auto: the database connections the progress line compares with")
    parser.add_argument("--deadline", help="with --auto: HH:MM ET today, the run's schedule: a miss is reported once and the loads go on")
    parser.add_argument("--hours", type=float, help="with --auto: a deadline this many hours from now")
    parser.add_argument("--begin", action="store_true",
                        help="before a load's first subpipeline: refuse it when a wait could never end, else mark its start (the "
                             "pipeline runs it; with --prerequisites it only checks)")
    parser.add_argument("--mark-stopped", action="store_true",
                        help="with --lane: record the subpipeline it took and did not finish as stopped (the pipeline, after a lane's process ended)")
    parser.add_argument("--subpipelines", "--steps", help="with --begin or --closure: the named subpipelines of the load, in order, comma-separated")
    parser.add_argument("--closure", action="store_true",
                        help="with --subpipelines: print the execution input that names those subpipelines and every subpipeline they wait for, in order")
    parser.add_argument("--auto", action="store_true", help="watch the loads and start each ready subpipeline when a slot is free")
    parser.add_argument("--slots", type=int, default=max(2, min(os.cpu_count() or 2, int(
        os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30 // 2))), help="loads running at once")
    args = parser.parse_args()
    RUN = args.run
    if args.documents:
        os.environ[DOCUMENTS] = args.documents
    if args.force:
        if args.finish or args.list or args.status or args.begin or args.prerequisites:
            print("--force goes with loads (the whole run, --lane, --only or --auto): the rest has no document to force", file=sys.stderr)
            return 2
        os.environ.setdefault(FORCE, forced_at())  # a lane is given its load's time by the worker
    if args.closure:  # a configuration check: the file alone, never the capture storage that resolving the inputs lists
        if not args.subpipelines:
            print("--closure names its subpipelines with --subpipelines", file=sys.stderr)
            return 2
        print(json.dumps({"steps": with_waits(defined(jobs_file()), args.subpipelines.split(","))}))
        return 0
    if args.clean_stopped:  # it needs the stores folder alone, never the deliveries
        from bezalel.rules import driving, loading

        if load_running():
            print("Stopped bundles are left as they are: a load is running, and a bundle it prepares has no run yet", file=sys.stderr)
            return 1
        try:
            released, kept = loading.release_stopped_of(STORES)
        except (driving.RunStopped, OSError) as error:
            print(f"Stopped bundles are left as they are: {type(error).__name__}", file=sys.stderr)
            return 1
        print(f"stopped bundles: {released} released to clean.sh, {kept} kept for an unfinished run")
        return 0
    subpipelines = clamped(load_jobs(), args.capacity)
    names = [subpipeline["name"] for subpipeline in subpipelines]
    for chosen in (args.start, args.only):
        if chosen and chosen not in names:
            print(f"No subpipeline named {chosen}", file=sys.stderr)
            return 2
    named = args.subpipelines.split(",") if args.subpipelines else None
    if args.lane and not (args.lane.isdigit() and int(args.lane) >= 1):
        print(f"No lane named {args.lane}", file=sys.stderr)
        return 2
    if args.list:
        for subpipeline in subpipelines:
            print(f"p{subpipeline.get('priority', 3)} {subpipeline['name']:30} {subpipeline['source']} {subpipeline['target']} {' '.join(one['capture'] for one in loads(subpipeline))}")
        return 0
    state = LOGS / f"chain-{RUN}.log"
    if args.status:  # read-only: the reader login only, no loader login, no wake lock, nothing written
        counted, reader_url, notice = status_inputs()
        if args.json:
            print(json.dumps(status_snapshot(subpipelines, counted, reader_url), indent=1))
            return 0
        if notice:
            print(notice)
        print("\n".join(status(subpipelines, counted, reader_url)))
        return 0
    env = {**os.environ, **load_env(STORES / "worker.env")}
    if not (args.prerequisites or args.catalog_status):
        # Every other path starts a load, resumes one or writes the finish: the infrastructure must have passed its checks.
        import readiness

        if not readiness.image_commit(ROOT):
            print("Not started: a load runs only in the loader image the build built from main, never from a checkout: "
                  "infra/load-pipeline/load.sh <subpipeline>...", file=sys.stderr)
            return 2
        refused = readiness.gate(STORES, database_generation(data_url(env)) if data_url(env) else "")
        if refused:
            print(f"Not started: {refused}", file=sys.stderr)
            return 2
    LOGS.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-dimsu", "-w", str(os.getpid())])
    if args.workers is not None:
        wanted = next((subpipeline for subpipeline in subpipelines if subpipeline["name"] == args.only), {})
        low, top = bounds_for(args.capacity, wanted.get("worker_gb", WORKER_GB))
        if not args.only or not low <= args.workers <= top:
            print(f"--workers goes with --only and is {low} to {top} on {args.capacity}", file=sys.stderr)
            return 2
        subpipelines = [{**subpipeline, "workers": args.workers} if subpipeline["name"] == args.only else subpipeline for subpipeline in subpipelines]
    if not args.prerequisites and data_url(env):
        try:
            outcome = ensure_store(state, store_id(data_url(env)), adopt=args.adopt_state,
                                   generation=database_generation(data_url(env)))
        except ValueError as refused:
            print(refused, file=sys.stderr)
            return 2
        if outcome == "set aside":
            print(f"{state.name} was not written for this store (another store, a database made again, or no marker): set aside "
                  "and kept beside it, and this store starts a fresh run state", flush=True)
        elif outcome == "adopted":
            print(f"{state.name} adopted as this store's, on your word", flush=True)
    if args.begin:  # once, before the first subpipeline: every wait can end, and a failure before this line is an earlier load's
        return begin(subpipelines, state, named, prerequisites=args.prerequisites)
    if args.mark_stopped:  # the worker, after a lane's process ended without success
        mark_lane_stopped(subpipelines, state, args.lane)
        return 0
    if args.prerequisites:
        # a lane checks its share of the subpipelines asked for, so the lanes together check every one
        asked = [subpipeline for subpipeline in subpipelines if not named or subpipeline["name"] in named]
        for subpipeline in asked[int(args.lane) - 1::len(lane_names(subpipelines, named, True))] if args.lane else asked:
            if args.only and subpipeline["name"] != args.only:
                continue
            print(f"{subpipeline['name']:30} {prerequisites(subpipeline, env)}", flush=True)
        return 0
    if args.catalog_status:
        for name, outcome in catch_up(subpipelines, state).items():
            print(f"{name:30} {outcome or 'not done'}")
        return 0
    if args.auto:
        deadline = None
        if args.hours:
            deadline = clock() + timedelta(hours=args.hours)
        elif args.deadline:
            hour, minute = map(int, args.deadline.split(":"))
            deadline = clock().replace(hour=hour, minute=minute, second=0, microsecond=0)
        if auto(subpipelines, state, args.slots, deadline=deadline, connections=args.connections, capacity=args.capacity,
                reader_url=data_url(load_env(STORES / "reader.env")) if (STORES / "reader.env").exists() else None):
            return 1
        return 0 if finish(env, state) else 1
    if not args.finish:
        if args.only:
            return 0 if run_only(next(subpipeline for subpipeline in subpipelines if subpipeline["name"] == args.only), env, state) else 1
        if args.lane:
            return 0 if run_lane(subpipelines, env, state, args.lane) else 1
        # one process, one lane: every subpipeline, or those from `--from` on in file order, each once what it waits for is done
        named = with_waits(subpipelines, names[names.index(args.start):]) if args.start else None
        if begin(subpipelines, state, named):
            return 2
        if not run_lane(subpipelines, env, state, "1", beside=False):
            return 1
    return 0 if finish(env, state) else 1


if __name__ == "__main__":
    raise SystemExit(main())
