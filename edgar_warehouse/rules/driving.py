"""Drive one Bookkeeping run to the end, with the platform's own commands (ticket 136).

Used by `load`. Each command runs in its own process under its duty's login (the
stores' `worker.env`, `governance.env`). Steps go in their declared order, several
workers on a step, each checking its own units, until every unit of the step is
verified; then `bookkeeping finalize`.

A unit left waiting on busy prerequisites or leases is claimed again on the next
pass. A unit that failed its work or its checks stops the run, which stays
resumable: drive the same run again.
"""

from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import sys
import time
from edgar_warehouse.database_connections import configured, url_variable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlparse

from edgar_warehouse.bookkeeping.clean.engine import CONTENTION
from edgar_warehouse.rules import error_log

DUTIES = ("worker", "governance")
# Seconds to wait after a pass that moved nothing: the units left are under another attempt's lease.
PAUSE = 15


class RunStopped(ValueError):
    """A run that cannot start or did not complete, with the reason."""


def exports(path: Path) -> dict[str, str | None]:
    """One env file, line by line: a key the file unsets is None, so no login leaks in from the caller's shell."""
    values = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            parts = shlex.split(line)
            if parts and parts[0] == "unset":
                values.update(dict.fromkeys(parts[1:]))
            elif parts and parts[0] == "export":
                key, _, value = parts[1].partition("=")
                values[key] = value
        except (ValueError, IndexError):
            raise RunStopped(f"{path} line {number} is not an export or unset line") from None
    return values


def duties(stores: Path) -> dict[str, dict[str, str | None]]:
    """Each duty's connection settings, from the local stores' private env files. The owners' logins
    (`connection.env`) are never read: a load does no schema work."""
    found = {}
    for duty in DUTIES:
        path = stores / f"{duty}.env"
        if not path.is_file():
            raise RunStopped(f"{path} is missing: start the stores with infra/scripts/local-test-stores.py up <name>")
        found[duty] = exports(path)
    return found


def manifest_root(env: dict[str, dict[str, str | None]]) -> Path:
    """The local folder a load works in: `BOOKKEEPING_WORK_FOLDER` when the run documents sit in an object store, else the
    folder `BOOKKEEPING_MANIFEST_ROOT` names (a `file://` URI or a plain path)."""
    value = env["worker"].get("BOOKKEEPING_WORK_FOLDER") or env["worker"].get("BOOKKEEPING_MANIFEST_ROOT") or ""
    parsed = urlparse(value)
    if parsed.scheme == "file":
        return Path(unquote(parsed.path))
    if parsed.scheme or not value:
        raise RunStopped("BOOKKEEPING_MANIFEST_ROOT must name a local folder (file:// or a path), or BOOKKEEPING_WORK_FOLDER must")
    return Path(value)


def stop_tree(pid: int) -> None:
    """Stop a process and every process it started: its process group on Linux and macOS, its tree on Windows."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, check=False)
    else:
        os.killpg(pid, signal.SIGKILL)


def run_command(command: list[str], env: dict, timeout: float) -> subprocess.CompletedProcess:
    """The command with its output, in a process group of its own: past the timeout the whole group is stopped, the worker
    processes it started too, since a worker left running merges on beside the next attempt and both write the same file."""
    child = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        stdout, stderr = child.communicate(timeout=timeout)
    except BaseException:  # the deadline, or an interrupt of the caller: the command's own session no longer hears the terminal
        stop_tree(child.pid)
        try:
            child.communicate(timeout=30)
        except subprocess.TimeoutExpired:  # a process that left the group holds the pipes: they are not waited for
            child.kill()
        raise
    return subprocess.CompletedProcess(command, child.returncode, stdout, stderr)


class Commands:
    """The platform's own commands, each run as its duty's login in its own process."""

    def __init__(self, env: dict[str, dict[str, str | None]], reports: str, *, deadline: float, log: Path,
                 workers: int = 1):
        if workers < 1:
            raise RunStopped("At least one worker")
        self.env, self.reports, self.deadline, self.log, self.workers = env, reports, deadline, log, workers
        self._book = None
        # The platform's command in its own process, on this interpreter: the same code.
        self.command = [sys.executable, "-c", "from edgar_warehouse.cli import main; raise SystemExit(main())"]

    def __call__(self, duty: str, *args: str) -> str:
        environment = {**os.environ, **self.env[duty]}
        environment = {key: value for key, value in environment.items() if value is not None}
        try:
            done = run_command([*self.command, *args], environment, max(1.0, self.deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise RunStopped(f"{' '.join(args[:3])} did not finish before the deadline") from None
        if done.returncode not in (0, 3):
            # Its message can hold a login or an address: it goes to a private file, never the screen.
            error_log.write(self.log, f"$ {' '.join(args)}\n{done.stderr}\n")
            raise RunStopped(f"{' '.join(args[:3])} failed with status {done.returncode}; its message is in {self.log}")
        return done.stdout

    def book(self):
        """The worker login's Bookkeeping, opened once for the run: the driver reads status twice a step, and a
        process with its own database session for each read was about twelve sessions a bundle on a hosted store."""
        if self._book is None:
            from edgar_warehouse.bookkeeping.clean.database import get_engine
            from edgar_warehouse.bookkeeping.clean.engine import Bookkeeping

            from edgar_warehouse.database_connections import owner_url

            if not configured("bookkeeping", self.env["worker"]):
                raise RunStopped(f"The worker.env of these stores names no {url_variable('bookkeeping')}")
            self._book = Bookkeeping(get_engine(owner_url("bookkeeping", self.env["worker"])))
        return self._book

    def status(self, run_id: str, step: str | None = None) -> dict:
        try:
            found = self.book().status(run_id, limit=1000, step=step)
        except RunStopped:
            raise
        except Exception as exc:
            # Its message can hold a login or an address: it goes to a private file, never the screen.
            error_log.write(self.log, f"$ bookkeeping status {run_id}\n{exc}\n")
            raise RunStopped(f"bookkeeping status {run_id} failed ({type(exc).__name__}); its message is in {self.log}") from None
        return json.loads(json.dumps(found, default=str))  # as the command prints it: times and the like as text

    def close(self) -> None:
        if self._book is not None:
            self._book.engine.dispose()
            self._book = None

    def drive(self, run_id: str, steps: list[dict]) -> dict:
        """Each step's workers, in step order, until nothing is left."""
        for step in steps:
            profile = step["operation"]
            # The step's own counts: exact however many units it has.
            found = self.status(run_id, step["name"])
            while time.monotonic() < self.deadline:
                if found["counts"] and set(found["counts"]) == {"verified"}:
                    break
                # No more workers than units left: a one-unit step (a merge) gets one.
                left = sum(n for state, n in found["counts"].items() if state != "verified")
                work = ("worker", "workers", "work", profile, run_id, "--reports", self.reports, "--limit", "100")
                with ThreadPoolExecutor(max(1, min(self.workers, left))) as pool:
                    list(pool.map(lambda _: self(*work), range(max(1, min(self.workers, left)))))
                before, found = found["counts"], self.status(run_id, step["name"])
                if found["counts"] == before:
                    time.sleep(PAUSE)
                failed = [i for i in found["items"] if i["state"] == "waiting" and i.get("error") != CONTENTION]
                if failed:
                    raise RunStopped(f"step {step['name']}: unit {failed[0]['unit_key']} failed "
                                     f"({failed[0].get('error')}); see bookkeeping status {run_id} --step "
                                     f"{step['name']}, fix it, then drive run {run_id} again")
            else:
                raise RunStopped(f"step {step['name']} did not finish before the deadline; drive run {run_id} again")
        return json.loads(self("worker", "bookkeeping", "finalize", run_id))


def run_steps(document: dict, target: str) -> list[dict]:
    """The steps a run of the target holds in the database: none at grain `run`, whose loader does every step, so a
    driver that waited on them would wait for ever."""
    from edgar_warehouse.bookkeeping.clean.config import staged

    return staged(document["bookkeeping"]["targets"][target])["steps"]
