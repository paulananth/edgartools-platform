"""Watch a hosted load on AWS from the agent, read only on AWS.

    aws_watch.py watch <run> [--minutes 30]   report the run's finished, failed and store lines; the exit wakes the agent
    aws_watch.py install                      add the Stop hook to this project's .claude/settings.local.json
    aws_watch.py remove                       take the hook out again
    aws_watch.py hook                         what the hook runs: hold a turn open while a running load has no watcher

Standard library only, and Python 3.9: the hook runs under the system's Python. A watcher keeps its process id and how far
it read under `~/.local/share/edgartools/load-watch` (`LOAD_WATCH_STATE`), never in a checkout."""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SCRIPT = Path(__file__).resolve()
PYTHON = "/usr/bin/python3"
REGION = "us-east-1"
MACHINE = "edgartools-prod-load-run"  # one execution is one load, named by its run label
LOG_GROUP = "/edgartools/prod/load"
POLL_SECONDS = 30
REPORTED = re.compile(r" ET (?:store |chain done|scheduler stops|finish took)| done: | stopped| failed")
PROBLEM = re.compile(r" ET (?:\S+ stopped:|scheduler stops:)")  # a step or the finish is given up on; an attempt is retried


def aws(*args):
    """One AWS read as parsed JSON, or None when it could not be made."""
    command = [shutil.which("aws") or "/usr/local/bin/aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=12)
        return json.loads(done.stdout or "{}") if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def machine_arn(read):
    found = read("stepfunctions", "list-state-machines", "--query", f"stateMachines[?name=='{MACHINE}'].stateMachineArn")
    return found[0] if found else None


def state_folder():
    return Path(os.environ.get("LOAD_WATCH_STATE") or Path.home() / ".local/share/edgartools/load-watch")


def watched(run):
    """Whether a watcher process of this run is alive."""
    try:
        os.kill(int((state_folder() / f"{run}.pid").read_text()), 0)
    except (OSError, ValueError):
        return False
    return True


def now():
    return datetime.now(ZoneInfo("America/New_York")).strftime("%H:%M:%S ET")


def new_lines(read, run, read_to):
    """The run's state-file lines in CloudWatch after what was already read; `read_to` is moved past them."""
    prefix = f"chain-{run}.log: "
    page = read("logs", "filter-log-events", "--log-group-name", LOG_GROUP, "--log-stream-name-prefix", "keep/",
                "--filter-pattern", f'"{prefix}"', "--start-time", str(read_to["since"]))
    lines = []
    for event in sorted((page or {}).get("events", []), key=lambda event: event["timestamp"]):
        at, key = event["timestamp"], event["eventId"]
        if at < read_to["since"] or key in read_to["seen"]:
            continue
        if at > read_to["since"]:
            read_to["since"], read_to["seen"] = at, []
        read_to["seen"].append(key)
        if event["message"].startswith(prefix):
            lines.append(event["message"][len(prefix):].rstrip())
    return lines


def watch(run, minutes, read=aws, say=print, clock=time.monotonic, sleep=time.sleep):
    """Report until the execution ends (0 when it succeeded), a step is given up on or the run cannot be read (1), or the
    minutes pass (2)."""
    machine = machine_arn(read)
    arn = machine.replace(":stateMachine:", ":execution:") + f":{run}" if machine else None
    execution = read("stepfunctions", "describe-execution", "--execution-arn", arn) if arn else None
    if not execution:
        say(f"{now()} cannot read the execution {run}: check the run label and the AWS login")
        return 1
    folder = state_folder()
    folder.mkdir(parents=True, exist_ok=True)
    own, kept = folder / f"{run}.pid", folder / f"{run}.read.json"
    own.write_text(str(os.getpid()))
    try:
        started = int(datetime.fromisoformat(execution["startDate"]).timestamp() * 1000)
        read_to = json.loads(kept.read_text()) if kept.exists() else {"since": started, "seen": []}
        if read_to["since"] < started:  # the label's state is of an earlier execution
            read_to = {"since": started, "seen": []}
        end = clock() + minutes * 60
        while True:
            # the status is read before the lines, so an ended execution's last lines are read
            execution = read("stepfunctions", "describe-execution", "--execution-arn", arn)
            status = execution["status"] if execution else "UNREAD"
            lines = new_lines(read, run, read_to)
            for line in lines:
                if REPORTED.search(line):
                    say(line[:240])
            kept.write_text(json.dumps(read_to))
            if status not in ("RUNNING", "UNREAD"):
                why = " ".join(filter(None, (execution.get("error"), execution.get("cause"))))
                say(f"{now()} execution {run}: {status} {why[:400]}".rstrip())
                return 0 if status == "SUCCEEDED" else 1
            if any(PROBLEM.search(line) for line in lines):
                say(f"{now()} watcher ends: a step was given up on; the load may go on, so watch it again")
                return 1
            if clock() >= end:
                say(f"{now()} watcher ends after {minutes:g} min: execution {status}")
                return 2
            sleep(POLL_SECONDS)
    finally:
        if own.exists() and own.read_text() == str(os.getpid()):
            own.unlink()


def hook(given, read=aws, out=sys.stdout, err=sys.stderr):
    """The Stop hook: 2 sends the message back to the agent and keeps the turn open, once a turn. A check that cannot be
    made lets the turn end and says so."""
    machine = machine_arn(read)
    runs = read("stepfunctions", "list-executions", "--state-machine-arn", machine, "--status-filter", "RUNNING",
                "--query", "executions[].name") if machine else None
    if runs is None:
        print(json.dumps({"systemMessage": "Load watch: could not check AWS for a running load."}), file=out)
        return 0
    bare = [run for run in runs if not watched(run)]
    if not bare or given.get("stop_hook_active"):
        return 0
    for run in bare:
        print(f"Load {run} is running with no watcher. Start it with the Bash tool, run_in_background: "
              f'{PYTHON} -I "{SCRIPT}" watch {run}', file=err)
    return 2


def in_linked_worktree(path):
    """A linked worktree holds `.git` as a file; it is removed when its work ends, and a hook pointing into it breaks."""
    return any((folder / ".git").is_file() for folder in path.parents)


def own_entry(entry):
    return any(SCRIPT.name in one.get("command", "") and one.get("command", "").endswith(" hook") for one in entry.get("hooks", []))


def set_hook(settings, wanted):
    """The settings file with this script's Stop hook there once (`wanted`) or gone; everything else is kept."""
    held = json.loads(settings.read_text()) if settings.exists() else {}
    hooks = held.get("hooks", {})
    stops = [entry for entry in hooks.get("Stop", []) if not own_entry(entry)]
    if wanted:
        stops.append({"hooks": [{"type": "command", "command": f'{PYTHON} -I "{SCRIPT}" hook', "timeout": 30,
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
    spare.replace(settings)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aws_watch.py", description="Watch a hosted load on AWS from the agent.")
    commands = parser.add_subparsers(dest="command", required=True)
    watching = commands.add_parser("watch", help="watch one run until it ends, a step is given up on or the minutes pass")
    watching.add_argument("run")
    watching.add_argument("--minutes", type=float, default=30)
    for name in ("install", "remove"):
        change = commands.add_parser(name, help=f"{name} the Stop hook")
        change.add_argument("--settings", type=Path, default=Path.cwd() / ".claude/settings.local.json")
    commands.add_parser("hook", help="the Stop hook itself; reads the hook's input")
    args = parser.parse_args(argv)
    if args.command == "watch":
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so a stopped watcher takes its process id away
        return watch(args.run, args.minutes, say=lambda text: print(text, flush=True))
    if args.command == "hook":
        try:
            given = json.load(sys.stdin)
        except ValueError:
            given = {}
        return hook(given)
    if args.command == "install" and in_linked_worktree(SCRIPT):
        parser.error("run install from the main checkout: a worktree is removed, and the hook would point at nothing")
    set_hook(args.settings, args.command == "install")
    print(f"{args.command}: {args.settings}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
