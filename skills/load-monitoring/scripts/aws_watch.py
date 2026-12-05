"""Watch a hosted load on AWS from the agent, read only on AWS.

    aws_watch.py watch <run> [--minutes 30]   report the run's finished, failed and store lines; the exit wakes the agent
    aws_watch.py install                      add the Stop hook to this project's .claude/settings.local.json
    aws_watch.py remove                       take the hook out again
    aws_watch.py hook                         what the hook runs: hold a turn open while a running load has no watcher

Standard library only, and Python 3.9: the hook runs under the system's Python. A watcher holds a lock on its run for as
long as it lives, and keeps how far it read, under `~/.local/share/edgartools/load-watch` (`LOAD_WATCH_STATE`), never in a
checkout."""
import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

SCRIPT = Path(__file__).resolve()
PYTHON = "/usr/bin/python3"
REGION = "us-east-1"
MACHINE = "edgartools-prod-load-run"  # one execution is one load, named by its run label
LOG_GROUP = "/edgartools/prod/load"
POLL_SECONDS = 30
MISSES = 10  # polls in a row that could not be read end the watcher
REPORTED = re.compile(r" ET (?:store |limits |chain done|scheduler stops|finish took|controller moves)| done: | stopped| failed| is paused")
# a subpipeline or the finish is given up on (an attempt is retried; a subpipeline a drain holds back was asked to stay unstarted)
PROBLEM = re.compile(r" ET (?:\S+ stopped:(?! not started, the load is draining)|scheduler stops:)")


def aws(*args, timeout=12):
    """One AWS read as parsed JSON, or None when it could not be made. The default timeout fits two reads in the hook's."""
    command = [shutil.which("aws") or "/usr/local/bin/aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        return json.loads(done.stdout or "{}") if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def machine_arn(read):
    found = read("stepfunctions", "list-state-machines", "--query", f"stateMachines[?name=='{MACHINE}'].stateMachineArn")
    return found[0] if found else None


def state_folder():
    return Path(os.environ.get("LOAD_WATCH_STATE") or Path.home() / ".local/share/edgartools/load-watch")


def lock_path(run):
    return state_folder() / f"{run}.lock"


def watched(run):
    """Whether a live watcher holds the run's lock: the system lets it go however the process ends."""
    try:
        with lock_path(run).open() as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def now():
    return datetime.now(ZoneInfo("America/New_York")).strftime("%H:%M:%S ET")


def new_lines(read, run, read_to):
    """The run's state-file lines in CloudWatch after what was already read, None when they could not be read; `read_to` is
    moved past them."""
    prefix = f"chain-{run}.log: "
    page = read("logs", "filter-log-events", "--log-group-name", LOG_GROUP, "--log-stream-name-prefix", "keep/",
                "--filter-pattern", f'"{prefix}"', "--start-time", str(read_to["since"]))
    if page is None:
        return None
    lines = []
    for event in sorted(page.get("events", []), key=lambda event: event["timestamp"]):
        at, key = event["timestamp"], event["eventId"]
        if at < read_to["since"] or key in read_to["seen"]:
            continue
        if at > read_to["since"]:
            read_to["since"], read_to["seen"] = at, []
        read_to["seen"].append(key)
        if event["message"].startswith(prefix):
            lines.append(event["message"][len(prefix):].rstrip())
    return lines


def watch(run, minutes, read=partial(aws, timeout=60), say=print, clock=time.monotonic, sleep=time.sleep):
    """Report until the execution ends (0 when it succeeded); a subpipeline is given up on, AWS cannot be read or the run already
    has a watcher (1); or the minutes pass (2)."""
    folder = state_folder()
    folder.mkdir(parents=True, exist_ok=True)
    with lock_path(run).open("a") as lock:  # taken before any AWS read, so the hook sees a watcher that just started
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say(f"{now()} {run} already has a watcher: its exit reports the run")
            return 1
        return follow(run, minutes, folder / f"{run}.read.json", read, say, clock, sleep)


def follow(run, minutes, kept, read, say, clock, sleep):
    machine = machine_arn(read)
    arn = machine.replace(":stateMachine:", ":execution:") + f":{run}" if machine else None
    execution = read("stepfunctions", "describe-execution", "--execution-arn", arn) if arn else None
    if not execution:
        say(f"{now()} cannot read the execution {run}: check the run label and the AWS login")
        return 1
    started = int(datetime.fromisoformat(execution["startDate"]).timestamp() * 1000)
    read_to = json.loads(kept.read_text()) if kept.exists() else {"since": started, "seen": []}
    if read_to["since"] < started:  # the label's state is of an earlier execution
        read_to = {"since": started, "seen": []}
    end, misses = clock() + minutes * 60, 0
    while True:
        # the status is read before the lines, so an ended execution's last lines are read
        execution = read("stepfunctions", "describe-execution", "--execution-arn", arn)
        status = execution["status"] if execution else "UNREAD"
        lines = new_lines(read, run, read_to)
        misses = misses + 1 if execution is None or lines is None else 0
        for line in lines or []:
            if REPORTED.search(line):
                say(line[:240])
        kept.write_text(json.dumps(read_to))
        if status not in ("RUNNING", "UNREAD") and lines is not None:
            why = " ".join(filter(None, (execution.get("error"), execution.get("cause"))))
            say(f"{now()} execution {run}: {status} {why[:400]}".rstrip())
            return 0 if status == "SUCCEEDED" else 1
        if any(PROBLEM.search(line) for line in lines or []):
            say(f"{now()} watcher ends: a subpipeline was given up on; the load may go on, so watch it again")
            return 1
        if misses >= MISSES:
            say(f"{now()} watcher ends: AWS could not be read {misses} times in a row; check the AWS login")
            return 1
        if clock() >= end:
            unread = "; the last read failed" if misses else ""
            say(f"{now()} watcher ends after {minutes:g} min: execution {status}{unread}")
            return 2
        sleep(POLL_SECONDS)


def hook(given, read=aws, out=sys.stdout, err=sys.stderr):
    """The Stop hook: 2 sends the message back to the agent and keeps the turn open, once a turn. A turn that ends with a load
    unwatched, or with the check not made, says so."""
    machine = machine_arn(read)
    runs = read("stepfunctions", "list-executions", "--state-machine-arn", machine, "--status-filter", "RUNNING",
                "--query", "executions[].name") if machine else None
    if runs is None:
        print(json.dumps({"systemMessage": "Load watch: could not check AWS for a running load."}), file=out)
        return 0
    bare = [run for run in runs if not watched(run)]
    if not bare:
        return 0
    if given.get("stop_hook_active"):
        print(json.dumps({"systemMessage": f"Load watch: still no watcher on {', '.join(bare)}."}), file=out)
        return 0
    for run in bare:
        print(f"Load {run} is running with no watcher. Start it with the Bash tool, run_in_background: "
              f'{PYTHON} -I "{SCRIPT}" watch {run}', file=err)
    return 2


def in_linked_worktree(path):
    """A linked worktree holds `.git` as a file; it is removed when its work ends, and a hook pointing into it breaks."""
    return any((folder / ".git").is_file() for folder in path.parents)


def hook_command():
    """A script that is gone must not hold a turn: Python exits 2, the hook's own "keep the turn open", so it is tested first."""
    return f'test -f "{SCRIPT}" && {PYTHON} -I "{SCRIPT}" hook'


def own(hook_entry):
    command = hook_entry.get("command", "")
    return SCRIPT.name in command and command.endswith(" hook")


def without_own(entries):
    """The Stop entries with this script's hook taken out of each; an entry left with none is dropped."""
    kept = []
    for entry in entries:
        others = [one for one in entry.get("hooks", []) if not own(one)]
        if others or not entry.get("hooks"):
            kept.append({**entry, "hooks": others} if "hooks" in entry else entry)
    return kept


def set_hook(settings, wanted):
    """The settings file with this script's Stop hook there once (`wanted`) or gone; everything else is kept."""
    settings = settings.resolve()  # a linked settings file is written where it points
    held = json.loads(settings.read_text()) if settings.exists() else {}
    hooks = held.get("hooks", {})
    stops = without_own(hooks.get("Stop", []))
    if wanted:
        stops.append({"hooks": [{"type": "command", "command": hook_command(), "timeout": 30,
                                 "statusMessage": "Checking for an unwatched load"}]})
    if stops:
        held["hooks"] = {**hooks, "Stop": stops}
    elif "Stop" in hooks:
        held["hooks"] = {event: entries for event, entries in hooks.items() if event != "Stop"}
        if not held["hooks"]:
            del held["hooks"]
    settings.parent.mkdir(parents=True, exist_ok=True)
    spare = settings.with_name(settings.name + ".new")
    spare.write_text(json.dumps(held, indent=2) + "\n")
    if settings.exists():
        shutil.copymode(settings, spare)
    spare.replace(settings)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aws_watch.py", description="Watch a hosted load on AWS from the agent.")
    commands = parser.add_subparsers(dest="command", required=True)
    watching = commands.add_parser("watch", help="watch one run until it ends, a subpipeline is given up on or the minutes pass")
    watching.add_argument("run")
    watching.add_argument("--minutes", type=float, default=30)
    for name in ("install", "remove"):
        change = commands.add_parser(name, help=f"{name} the Stop hook")
        change.add_argument("--settings", type=Path, help="default: .claude/settings.local.json of the project root, the current folder")
    commands.add_parser("hook", help="the Stop hook itself; reads the hook's input")
    args = parser.parse_args(argv)
    if args.command == "watch":
        return watch(args.run, args.minutes, say=lambda text: print(text, flush=True))
    if args.command == "hook":
        try:
            given = json.load(sys.stdin)
        except ValueError:
            given = {}
        return hook(given)
    if args.command == "install" and in_linked_worktree(SCRIPT):
        parser.error("run install from the main checkout: a worktree is removed, and the hook would point at nothing")
    settings = args.settings
    if settings is None:
        if not any((Path.cwd() / mark).exists() for mark in (".claude", ".git")):
            parser.error(f"{Path.cwd()} is no project root: run from the folder the agent's session was started in")
        settings = Path.cwd() / ".claude/settings.local.json"
    set_hook(settings, args.command == "install")
    print(f"{args.command}: {settings}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
