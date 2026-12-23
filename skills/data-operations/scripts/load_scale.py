#!/usr/bin/env python3
"""Scale a running AWS load, its database workers and its lanes, from the database's and the task's CPU. Run outside the load.
A lane opens for each ready step that fits (`load_jobs.another_lane`), so more workers put more lanes to work, and fewer let fewer; a stated `lanes` ceiling that
holds steps back is raised with them.
Scaling up comes first: the limit is lowered only for a reason that holds, written with the change.

    load_scale.py <run>                            read once and say what it would change
    load_scale.py <run> --apply [--minutes 120]    change it, every ten minutes (`--every`), until the execution ends

It reads the database's CPU and lock waiters (`database-monitoring` telemetry: set `MONITOR_SNOWFLAKE_CONNECTION` and source
the reader's env file first), the load task's CPU and memory (Container Insights) and the load's store line (CloudWatch), and
writes `store_workers` and `lanes` to the load's limits (`load_limits`). It runs outside the load: a change of its thresholds takes no
build or deploy.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_limits  # noqa: E402

MONITOR = Path(__file__).resolve().parents[2] / "database-monitoring" / "scripts" / "db_monitor.py"
CLUSTER = "edgartools-prod-warehouse"
FAMILY = "edgartools-prod-load"
LOG_GROUP = "/edgartools/prod/load"
INSIGHTS = f"/aws/ecs/containerinsights/{CLUSTER}/performance"
EXECUTION = f"arn:aws:states:{load_limits.REGION}:{{account}}:execution:{FAMILY}-run:{{run}}"
NAMES = {"store_workers": "database workers", "lanes": "lanes"}
LOW, HIGH, STEP = 2, 16, 2  # the store limit's floor and ceiling, and one change
BUSY_IDLE, BUSY_WAIT, LOCKED = 15.0, 15.0, 3.0  # busy: CPU idle under, disk wait over (percent), or lock waiters at least
ROOM_IDLE = 25.0  # raise it with at least this much CPU idle, so a raise does not itself make the database busy
TASK_FULL = 0.85  # raise nothing when the task's CPU or memory is above this share


def busy(row: dict) -> str | None:
    """Why one telemetry row shows a busy database, or None."""
    if row["idle"] < BUSY_IDLE:
        return f"CPU {row['idle']:.0f}% idle"
    if row["wait"] > BUSY_WAIT:
        return f"disk wait {row['wait']:.0f}%"
    return f"{row['locks']:.1f} lock waiters" if row["locks"] >= LOCKED else None


def suggest(database: list[dict] | None, task: dict | None, store: dict | None, limit: int | None,
            ceiling: int | None = None) -> tuple[dict | None, str]:
    """The limits to set (`store_workers`, and `lanes` where a `ceiling` is stated), or None to leave them, and why. Each is raised
    whenever it holds steps back and nothing shows the database or the task busy. The workers are lowered, and the lanes with
    them, only for a reason that holds: both of the last two readings busy,
    so one busy reading never takes workers away."""
    if not database or limit is None:
        return None, "the database or the limit could not be read"
    found = [busy(row) for row in database]
    idle = sum(row["idle"] for row in database) / len(database)
    if len(found) == 2 and all(found):
        why = f"database busy in two readings running: {found[0]}, then {found[1]}"
        if store and store["in_use"] > limit:  # steps under way keep their workers: lowering again adds nothing yet
            return None, f"{why}: the last lowering is not yet in effect"
        return ({"store_workers": max(LOW, limit - STEP)} if limit > LOW else None), why
    seen = f"database CPU {idle:.0f}% idle"
    if any(found):
        return None, f"{seen}: busy in one reading ({next(filter(None, found))}), no reason yet to lower"
    if idle < ROOM_IDLE:
        return None, f"{seen}: no room to add"
    raised = {}
    if store and store["limit"] == limit and store["in_use"] >= limit and limit < HIGH:  # a line of another limit shows nothing of this
        raised["store_workers"] = min(HIGH, limit + STEP)
    if store and ceiling and store["lanes"] >= ceiling:
        raised["lanes"] = ceiling + STEP
    if not raised:
        return None, f"{seen}: no limit to raise holds a step back"
    if task is None or task["cpu"] >= TASK_FULL or task["memory"] >= TASK_FULL:
        return None, f"{seen}: the task has no room or could not be read"
    return raised, f"{seen}: room, and {store['in_use']} workers in use by {store['lanes']} lanes"


def telemetry_reading(text: str) -> list[dict] | None:
    """The last two telemetry rows, oldest first: CPU idle and disk wait in percent, and the lock waiters."""
    rows = [dict(re.findall(r"(cpu_idle_pct|cpu_wait_pct|waiting_on_locks_mean)=([0-9.]+)", line)) for line in text.splitlines()]
    return [{key: float(row[name]) for key, name in (("idle", "cpu_idle_pct"), ("wait", "cpu_wait_pct"), ("locks", "waiting_on_locks_mean"))}
            for row in rows if len(row) == 3][-2:] or None


def read_database(run_command=subprocess.run) -> list[dict] | None:
    try:
        done = run_command([sys.executable, str(MONITOR), "telemetry", "--minutes", "9", "--every", "3"],
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return telemetry_reading(done.stdout) if done.returncode == 0 else None


def events(logs, group: str, minutes: int, **filters) -> list[dict]:
    pages = logs.get_paginator("filter_log_events").paginate(
        logGroupName=group, startTime=int((time.time() - minutes * 60) * 1000), **filters)
    return sorted((event for page in pages for event in page["events"]), key=lambda event: event["timestamp"])


def read_task(logs) -> dict | None:
    found = events(logs, INSIGHTS, 6, filterPattern=f'{{ $.Type = "Task" && $.TaskDefinitionFamily = "{FAMILY}" }}')
    if not found:
        return None
    last = json.loads(found[-1]["message"])
    return {"cpu": last["CpuUtilized"] / last["CpuReserved"], "memory": last["MemoryUtilized"] / last["MemoryReserved"]}


def read_store(logs, run: str) -> dict | None:
    found = events(logs, LOG_GROUP, 21, logStreamNamePrefix="keep/", filterPattern=f'"chain-{run}.log: " "store "')
    for event in reversed(found):
        if line := re.search(r"store \S+: (\d+) of (\d+) workers in use; (\d+) lanes at work", event["message"]):
            return {"in_use": int(line[1]), "limit": int(line[2]), "lanes": int(line[3])}
    return None


def once(run: str, apply: bool, clients: dict, database=read_database, say=print) -> None:
    """One reading and, with `apply`, the change it calls for."""
    store, task = read_store(clients["logs"], run), read_task(clients["logs"])
    rows = database()  # up to two minutes: before the limits are read, so a change made meanwhile is the one built on
    found = load_limits.read(f"ssm:{load_limits.PARAMETER}", lambda: clients["ssm"])
    limits = load_limits.parse(found[0], load_limits.jobs()) if found else None
    limit = (limits or {}).get("store_workers") or (store or {}).get("limit")
    now = {"store_workers": limit, "lanes": (limits or {}).get("lanes")}
    new, why = suggest(rows if limits is not None else None, task, store, limit, now["lanes"])
    change = ", ".join(f"{NAMES[key]} from {now[key]} to {value}" for key, value in (new or {}).items())
    at = datetime.now(ZoneInfo("America/New_York")).strftime("%H:%M ET")
    if new is None:
        say(f"{at} database workers stay {limit}: {why}")
    elif not apply:
        say(f"{at} would set {change}: {why}")
    else:
        version = load_limits.store(lambda: clients["ssm"], {**limits, **new, "reason": why[:load_limits.REASON_CHARS]},
                                    f"ssm:{load_limits.PARAMETER}")
        raced = "" if int(version) == int(found[1]) + 1 else "; a change made meanwhile was overwritten: set it again"
        say(f"{at} set {change} (version {version}): {why}{raced}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="load_scale.py", description="Scale a running load's database workers and lanes.")
    parser.add_argument("run")
    parser.add_argument("--apply", action="store_true", help="write the change; without it, only say it")
    parser.add_argument("--every", type=float, default=10, help="minutes between readings: the database's telemetry lags")
    parser.add_argument("--minutes", type=float, default=0, help="keep adjusting this long; 0 reads once")
    args = parser.parse_args(argv)
    import boto3

    clients = {name: boto3.client(service, region_name=load_limits.REGION)
               for name, service in (("logs", "logs"), ("ssm", "ssm"), ("states", "stepfunctions"), ("sts", "sts"))}
    execution = EXECUTION.format(account=clients["sts"].get_caller_identity()["Account"], run=args.run)
    end = time.monotonic() + args.minutes * 60
    while True:
        failed = False
        try:
            if clients["states"].describe_execution(executionArn=execution)["status"] != "RUNNING":
                print(f"execution {args.run} has ended")
                return 0
            once(args.run, args.apply, clients, say=lambda text: print(text, flush=True))
        except Exception as error:  # noqa: BLE001  one reading that breaks changes nothing; an error can quote an address
            failed = True
            print(f"reading failed: {type(error).__name__}; nothing changed", flush=True)
            if type(error).__name__ == "ExecutionDoesNotExist":  # a wrong run label: no later reading can differ
                return 1
        if time.monotonic() + args.every * 60 > end:
            return 2 if args.minutes else int(failed)
        time.sleep(args.every * 60)


if __name__ == "__main__":
    sys.exit(main())
