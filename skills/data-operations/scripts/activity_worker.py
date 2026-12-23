#!/usr/bin/env python3
"""Run the load pipeline's tasks in the loader image: take a task from Step Functions, run it, report how it ended.

    ACTIVITY_ARN=<arn> AWS_ENDPOINT_URL_SFN=<url> python activity_worker.py

A task's input says what to run: `{"action": "readiness"}`, `{"action": "begin", "steps": [...]}` (named subpipelines: refuse the
load when a wait could never end, else mark its start), `{"action": "lanes"}` (the same for every subpipeline, then the load's
slots as the task's output), `{"action": "lane", "lane": "<number>", "prerequisites": false}`, `{"action": "step", "step": "<name>", "prerequisites": false}`,
`{"action": "finish"}` (what follows the loads: the derived tables and the links), or `{"action": "refresh"}` (the mirror applies the load's
writes now). The worker holds every slot of the load at once; a slot's lane
opens when a ready subpipeline waits and no open lane is idle, and takes the next subpipeline whose waits are done, until none is left. It
sends a heartbeat while a task runs, so the state machine learns of a worker that died. Each task's output goes to this
container's log; the run's own logs stay in `LOGS`. Beside the tasks, the controller (`load_jobs.control`) follows the limits
stated outside the load (`load_limits`, from `LOAD_LIMITS`): it moves a running subpipeline only to the workers stated for it.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # load_jobs sits beside this file
MIRROR_REFRESH = HERE.parents[1] / "data-platform" / "scripts" / "exposure" / "mirror_refresh.py"
HEARTBEAT_SECONDS = 60
RETRY_POLL_SECONDS = 5


def forced(task: dict) -> list[str]:
    """`--force`: the task's load ignores the Change Journal and processes every document again (a prerequisite check has none to force)."""
    return ["--force"] if task.get("force") and not task.get("prerequisites") else []


def named_files(task: dict) -> list[str]:
    """`--documents`: the task's load takes only these files. A name is text with no comma; any other shape is refused."""
    files = task.get("files") or []
    if not isinstance(files, list) or not all(isinstance(one, str) and one and "," not in one and one[0] != "-" for one in files):
        raise ValueError("files is a list of file names")
    return ["--documents", ",".join(files)] if files else []


def named_steps(task: dict) -> list[str]:
    """`--subpipelines`: a prerequisite check of named subpipelines checks only those; it writes no run state that says which were named."""
    steps = task.get("steps") or []
    return ["--subpipelines", ",".join(steps)] if task.get("prerequisites") and steps and all(isinstance(one, str) and one for one in steps) else []


def begin_command(task: dict) -> list[str]:
    """Before a load's first subpipeline: every wait must be able to end (named subpipelines in their order), then the start is marked.
    Files are asked of one subpipeline: a load that names them names exactly that step, and is no prerequisite check."""
    named = task.get("steps")
    if named_files(task) and (not isinstance(named, list) or len(named) != 1 or task.get("prerequisites")):
        raise ValueError("files go with exactly one step, and not with a prerequisite check")
    return [sys.executable, str(HERE / "load_jobs.py"), "--begin",
            *(["--steps", ",".join(named)] if named else []), *(["--prerequisites"] if task.get("prerequisites") else [])]


def command(task: dict) -> list[str]:
    """The command a task runs. An input of any other shape is refused, never guessed."""
    if task.get("action") == "begin" and isinstance(task.get("steps"), list) and task["steps"] \
            and all(isinstance(name, str) and name for name in task["steps"]):
        return begin_command(task)
    if task.get("action") == "readiness":
        return [sys.executable, str(HERE / "readiness.py")]
    if task.get("action") == "lane" and isinstance(task.get("lane"), str) and task["lane"]:
        return [sys.executable, str(HERE / "load_jobs.py"), "--lane", task["lane"], *(["--prerequisites"] if task.get("prerequisites") else []), *named_steps(task), *forced(task), *named_files(task)]
    if task.get("action") == "finish":
        return [sys.executable, str(HERE / "load_jobs.py"), "--finish"]
    if task.get("action") == "refresh":
        return [sys.executable, str(MIRROR_REFRESH)]
    if task.get("action") == "step" and isinstance(task.get("step"), str) and task["step"]:
        return [sys.executable, str(HERE / "load_jobs.py"), "--only", task["step"], *(["--prerequisites"] if task.get("prerequisites") else []), *forced(task), *named_files(task)]
    raise ValueError(f"a task is readiness, begin with its subpipelines, lanes, a lane or a subpipeline with its name, finish or refresh, not {sorted(task)}")


def mark_stopped(task: dict, code: int, start) -> None:
    """A lane that ended without success may have written nothing: record the subpipeline it held, so no subpipeline waits on it."""
    if code and task.get("action") == "lane" and not task.get("prerequisites"):
        start([sys.executable, str(HERE / "load_jobs.py"), "--lane", task["lane"], "--mark-stopped"]).wait()


def begin_as_one(task: dict, slots: Slots | None) -> None:
    """What every lane of the load this task begins shares: its slots ask again, and a forced load has one time, whenever a lane opens."""
    import load_jobs

    if slots:
        slots.over = False
    os.environ.pop(load_jobs.FORCE, None)
    if forced(task):
        os.environ[load_jobs.FORCE] = load_jobs.forced_at()


def beat(client, token: str) -> bool:
    """Tell the execution that a task is alive; False when it gave up on the task. A heartbeat that fails is sent again at the next one."""
    try:
        client.send_task_heartbeat(taskToken=token)
    except client.exceptions.TaskTimedOut:
        return False
    except Exception as error:  # noqa: BLE001  the execution waits through several missed ones
        print(f"heartbeat failed: {type(error).__name__}", flush=True)
    return True


def wait_to_open(client, token: str, lane: str, slots: Slots, every: float) -> bool | None:
    """Hold a lane's task, with its heartbeat, until its lane opens (True) or the load has nothing left to take (None); False when the
    execution gave up on the task."""
    last = time.monotonic()
    while (opens := slots.opens(lane)) is False:
        if time.monotonic() - last >= every:
            last = time.monotonic()
            if not beat(client, token):
                return False
        time.sleep(slots.every)
    return opens


def run_task(client, token: str, task: dict, start=subprocess.Popen, every: float = HEARTBEAT_SECONDS, slots: Slots | None = None) -> int:
    """Run one task to its end and report it. Returns the exit code (-1 when the input was refused). A load's lane waits in its slot
    until it opens; a prerequisite check's starts at once."""
    if task.get("action") == "lanes":  # read from the load jobs file in this image: the state machine names no lane
        try:
            argv = begin_command(task)
        except ValueError as refused:
            client.send_task_failure(taskToken=token, error="BadInput", cause=str(refused))
            return -1
        begin_as_one(task, slots)
        code = start(argv).wait()
        if code:
            client.send_task_failure(taskToken=token, error=f"Exit{code}", cause="load_jobs.py --begin refused or failed: read the worker's log")
        else:
            client.send_task_success(taskToken=token, output=json.dumps({"lanes": lanes(task), "steps": task.get("steps") or []}))
        return code
    try:
        argv = command(task)
    except ValueError as refused:
        client.send_task_failure(taskToken=token, error="BadInput", cause=str(refused))
        return -1
    if task.get("action") == "begin":
        begin_as_one(task, slots)
    slot = slots if task.get("action") == "lane" and not task.get("prerequisites") else None
    if slot:
        opens = wait_to_open(client, token, task["lane"], slot, every)
        if opens is False:
            return -1
        if opens is None:
            client.send_task_success(taskToken=token, output=json.dumps({"exit": 0, **task}))
            return 0
    try:
        return run_process(client, token, task, argv, start, every)
    finally:
        if slot:
            slot.closed(task["lane"])


def run_process(client, token: str, task: dict, argv: list[str], start, every: float) -> int:
    """Run a task's command to its end, with its heartbeat, and report it. Returns its exit code."""
    process = start(argv)
    while True:
        try:
            code = process.wait(timeout=every)
            break
        except subprocess.TimeoutExpired:
            if not beat(client, token):  # the execution gave up on this task: stop the work it no longer waits for
                process.terminate()
                code = process.wait()
                mark_stopped(task, code, start)
                return code
    mark_stopped(task, code, start)
    if code == 0:
        client.send_task_success(taskToken=token, output=json.dumps({"exit": 0, **task}))
    else:
        client.send_task_failure(taskToken=token, error=f"Exit{code}",
                                 cause=f"{' '.join(Path(a).name for a in argv[1:])} ended with {code}: read the worker's log and the run's log")
    return code


def lanes(task: dict) -> list[str]:
    """The slots of the load a `lanes` task begins, by number."""
    import load_jobs

    return load_jobs.lane_names(load_jobs.load_jobs(), task.get("steps"), bool(task.get("prerequisites")))


class Slots:
    """The lanes this worker has open, and the one question the waiting slots share: does another open now (`asks`, given the open lanes
    and the slot)? It is asked at most once in `every` seconds however many slots wait, since each asking reads the load's state."""

    def __init__(self, asks, every: float = 1.0):
        self.asks, self.every, self.lock, self.opened, self.asked, self.over = asks, every, threading.Lock(), set(), 0.0, False

    def opens(self, lane: str) -> bool | None:
        """Whether the lane opens now (it is then counted open); None once the load has no subpipeline left to take."""
        with self.lock:
            if self.over:
                return None
            if time.monotonic() - self.asked < self.every:
                return False
            self.asked = time.monotonic()
            answer = self.asks(set(self.opened), lane)
            self.over = answer is None
            if answer:
                self.opened.add(lane)
            return answer

    def closed(self, lane: str) -> None:
        with self.lock:
            self.opened.discard(lane)


def load_slots() -> Slots:
    """The slots of the load this worker runs."""
    import load_jobs

    subpipelines, state = load_jobs.load_jobs(), load_jobs.LOGS / f"chain-{load_jobs.RUN}.log"
    return Slots(lambda opened, lane: load_jobs.another_lane(subpipelines, state, opened, lane))


def work(client, activity: str, start=subprocess.Popen, tasks: int | None = None, slots: Slots | None = None) -> None:
    """Take tasks until stopped (or `tasks` of them, for a test), one at a time. A poll that finds none returns empty and
    polls again."""
    name = f"{socket.gethostname()}-{threading.get_ident()}"
    taken = 0
    while tasks is None or taken < tasks:
        try:
            task = client.get_activity_task(activityArn=activity, workerName=name)
        except Exception as error:  # noqa: BLE001  a failed poll costs this poller a few seconds, never its slot
            print(f"poll failed: {type(error).__name__}; polling again", flush=True)
            time.sleep(RETRY_POLL_SECONDS)
            continue
        if not task.get("taskToken"):
            continue
        taken += 1
        print(f"task: {task['input']}", flush=True)
        try:
            run_task(client, task["taskToken"], json.loads(task["input"]), start, slots=slots)
        except Exception as error:  # noqa: BLE001  the task fails, the poller stays
            print(f"task failed in the worker: {type(error).__name__}", flush=True)
            try:
                client.send_task_failure(taskToken=task["taskToken"], error="WorkerError", cause=type(error).__name__)
            except Exception:  # noqa: BLE001  the heartbeat timeout reports it instead
                pass


def work_at_once(clients: list, activity: str, start=subprocess.Popen, tasks: int | None = None, slots: Slots | None = None) -> None:
    """One poller per client, each taking one task at a time: as many tasks run at once as there are clients."""
    pollers = [threading.Thread(target=work, args=(client, activity, start, tasks, slots), daemon=True) for client in clients]
    for poller in pollers:
        poller.start()
    for poller in pollers:
        poller.join()


def main() -> int:
    import boto3
    from botocore.config import Config

    import load_jobs

    threading.Thread(target=load_jobs.control, daemon=True).start()
    # One poller for each slot a load can have: a slot with no poller would miss its heartbeat. They share one client.
    client = boto3.client("stepfunctions", config=Config(max_pool_connections=load_jobs.LANE_SLOTS))
    work_at_once([client] * load_jobs.LANE_SLOTS, os.environ["ACTIVITY_ARN"], slots=load_slots())
    return 0


if __name__ == "__main__":
    sys.exit(main())
