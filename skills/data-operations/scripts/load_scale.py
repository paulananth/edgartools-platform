#!/usr/bin/env python3
"""Adjust a running AWS load's database worker limit from the database's and the task's CPU. Run outside the load.

    load_scale.py <run>                            read once and say what it would change
    load_scale.py <run> --apply [--minutes 120]    change it, every ten minutes (`--every`), until the execution ends

It reads the database's CPU and lock waiters (`database-monitoring` telemetry: set `MONITOR_SNOWFLAKE_CONNECTION` and source
the reader's env file first), the load task's CPU and memory (Container Insights) and the load's store line (CloudWatch), and
writes `store_workers` to the load's limits (`load_limits`). The thresholds are here, never in the load's image: a change of
them takes no build.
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
LOW, HIGH, STEP = 2, 16, 2  # the store limit's floor and ceiling, and one change
BUSY_IDLE, BUSY_WAIT, LOCKED = 15.0, 15.0, 3.0  # lower it: CPU idle under, disk wait over (percent), or lock waiters at least
ROOM_IDLE, ROOM_WAIT = 40.0, 10.0  # raise it only with this much CPU idle and no more disk wait than this
TASK_FULL = 0.85  # raise nothing when the task's CPU or memory is above this share


def suggest(database: dict | None, task: dict | None, store: dict | None, limit: int | None) -> tuple[int | None, str]:
    """The database worker limit to set, or None to leave it, and why. Lowered when the database is busy, whatever else is
    unread; raised only when the limit is what holds steps back and the database and the task both have room."""
    if database is None or limit is None:
        return None, "the database or the limit could not be read"
    idle, wait, locks = database["idle"], database["wait"], database["locks"]
    seen = f"database CPU {idle:.0f}% idle, disk wait {wait:.0f}%, {locks:.1f} lock waiters"
    if idle < BUSY_IDLE or wait > BUSY_WAIT or locks >= LOCKED:
        return (max(LOW, limit - STEP) if limit > LOW else None), f"{seen}: busy"
    if idle < ROOM_IDLE or wait >= ROOM_WAIT or locks >= 1:
        return None, f"{seen}: no room to add"
    if store is None or store["in_use"] < limit:
        return None, f"{seen}: the limit holds no step back"
    if task is None or task["cpu"] >= TASK_FULL or task["memory"] >= TASK_FULL:
        return None, f"{seen}: the task has no room or could not be read"
    return (min(HIGH, limit + STEP) if limit < HIGH else None), f"{seen}: room, and {store['in_use']} workers in use"


def telemetry_reading(text: str) -> dict | None:
    """The mean of the last two telemetry rows: CPU idle and disk wait in percent, and the lock waiters."""
    rows = [dict(re.findall(r"(cpu_idle_pct|cpu_wait_pct|waiting_on_locks_mean)=([0-9.]+)", line)) for line in text.splitlines()]
    rows = [row for row in rows if len(row) == 3][-2:]
    if not rows:
        return None
    return {key: sum(float(row[name]) for row in rows) / len(rows)
            for key, name in (("idle", "cpu_idle_pct"), ("wait", "cpu_wait_pct"), ("locks", "waiting_on_locks_mean"))}


def read_database(run_command=subprocess.run) -> dict | None:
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
        if line := re.search(r"store \S+: (\d+) of (\d+) workers in use", event["message"]):
            return {"in_use": int(line[1]), "limit": int(line[2])}
    return None


def once(run: str, apply: bool, clients: dict, database=read_database, say=print) -> None:
    """One reading and, with `apply`, the change it calls for."""
    store, task = read_store(clients["logs"], run), read_task(clients["logs"])
    found = load_limits.read(f"ssm:{load_limits.PARAMETER}", lambda: clients["ssm"])
    limits = load_limits.parse(found[0], load_limits.jobs()) if found else None
    limit = (limits or {}).get("store_workers") or (store or {}).get("limit")
    new, why = suggest(database() if limits is not None else None, task, store, limit)
    at = datetime.now(ZoneInfo("America/New_York")).strftime("%H:%M ET")
    if new is None:
        say(f"{at} database limit stays {limit}: {why}")
    elif not apply:
        say(f"{at} database limit would go from {limit} to {new}: {why}")
    else:
        version = load_limits.store(clients["ssm"], {**limits, "store_workers": new})
        say(f"{at} database limit from {limit} to {new} (version {version}): {why}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="load_scale.py", description="Adjust a running load's database worker limit.")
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
        if clients["states"].describe_execution(executionArn=execution)["status"] != "RUNNING":
            print(f"execution {args.run} has ended")
            return 0
        try:
            once(args.run, args.apply, clients, say=lambda text: print(text, flush=True))
        except Exception as error:  # noqa: BLE001  one reading that breaks changes nothing; an error can quote an address
            print(f"reading failed: {type(error).__name__}; nothing changed", flush=True)
        if time.monotonic() + args.every * 60 > end:
            return 0 if not args.minutes else 2
        time.sleep(args.every * 60)


if __name__ == "__main__":
    sys.exit(main())
