"""The agent's watch of an AWS load: the watcher's report and exits, the Stop hook's verdicts, and the hook's settings."""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/load-monitoring/scripts/aws_watch.py"
spec = importlib.util.spec_from_file_location("aws_watch", SCRIPT)
aws_watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aws_watch)

MACHINE = "arn:aws:states:us-east-1:000000000000:stateMachine:edgartools-prod-load-run"
STARTED = "2030-01-02T08:00:00.000000-05:00"
START_MS = 1893589200000


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("LOAD_WATCH_STATE", str(tmp_path / "state"))
    return tmp_path / "state"


def event(number, text, run="aws-1"):
    return {"eventId": f"e{number}", "timestamp": START_MS + number, "message": f"chain-{run}.log: 01-02 08:00:0{number % 10} ET {text}"}


class Cloud:
    """AWS as the script reads it: one status a `describe-execution` after the first look, the log events present."""

    def __init__(self, statuses=("SUCCEEDED",), events=(), running=(), unread_lines=0):
        self.statuses, self.events, self.running, self.looks = list(statuses), list(events), list(running), 0
        self.unread_lines = unread_lines

    def __call__(self, *args):
        if args[1] == "list-state-machines":
            return [MACHINE]
        if args[1] == "list-executions":
            return self.running
        if args[1] == "describe-execution":
            self.looks += 1
            status = self.statuses[min(max(self.looks - 2, 0), len(self.statuses) - 1)]
            return {"status": status, "startDate": STARTED, **({"error": "LoadFailed"} if status == "FAILED" else {})}
        if self.unread_lines:
            self.unread_lines -= 1
            return None
        since = int(args[args.index("--start-time") + 1])
        return {"events": [one for one in self.events if one["timestamp"] >= since]}


def run_watch(cloud, minutes=30, ticks=None):
    said, clock = [], iter(ticks or [0.0] * 100)
    code = aws_watch.watch("aws-1", minutes, read=cloud, say=said.append, clock=lambda: next(clock), sleep=lambda _: None)
    return code, said


def test_the_watcher_reports_finished_steps_and_the_store_line_and_ends_with_the_execution(state):
    cloud = Cloud(events=[event(1, "company attempt 1 start"), event(2, "company done: Done: 3 documents loaded"),
                          event(3, "store hosted: 2 of 8 workers in use"), event(4, "chain done")])
    code, said = run_watch(cloud)
    assert code == 0
    assert [line.split(" ET ", 1)[1] for line in said[:3]] == [
        "company done: Done: 3 documents loaded", "store hosted: 2 of 8 workers in use", "chain done"]
    assert said[-1].endswith("execution aws-1: SUCCEEDED") and len(said) == 4
    assert not aws_watch.watched("aws-1")


def test_the_next_watcher_of_a_run_reports_only_what_is_new():
    cloud = Cloud(events=[event(1, "a done: Done: 1 documents loaded")])
    run_watch(cloud)
    cloud.events.append(event(2, "b done: Done: 1 documents loaded"))
    cloud.looks = 0
    _, said = run_watch(cloud)
    assert [line for line in said if " done: " in line] == ["01-02 08:00:02 ET b done: Done: 1 documents loaded"]


@pytest.mark.parametrize("line", ["ipo stopped: a retry cannot change this failure",
                                  "ipo stopped: not started, its lane stopped at company",
                                  "finish stopped: links: the load is not done",
                                  "scheduler stops: ipo cannot start"])
def test_a_step_given_up_on_ends_the_watcher(line):
    code, said = run_watch(Cloud(statuses=["RUNNING"], events=[event(1, line)]))
    assert code == 1 and line in said[0] and "given up on" in said[-1]


@pytest.mark.parametrize("line", ["ipo attempt 1 stopped rc=1: connection lost", "chain done",
                                  "ipo stopped: not started, the load is draining", "limits applied: version 3: store 10"])
def test_a_retried_attempt_a_drain_and_the_end_of_the_steps_do_not_end_the_watcher(line):
    code, said = run_watch(Cloud(statuses=["RUNNING", "SUCCEEDED"], events=[event(1, line)]))
    assert code == 0 and line in said[0]


def test_a_failed_execution_is_reported_with_its_error():
    code, said = run_watch(Cloud(statuses=["FAILED"]))
    assert code == 1 and said[-1].endswith("execution aws-1: FAILED LoadFailed")


def test_the_watcher_ends_at_its_deadline_and_a_run_it_watches_counts_as_watched():
    seen, said = [], []
    code = aws_watch.watch("aws-1", 1, read=Cloud(statuses=["RUNNING"]), say=said.append,
                           clock=iter([0.0, 30.0, 61.0]).__next__, sleep=lambda _: seen.append(aws_watch.watched("aws-1")))
    assert code == 2 and said[-1].endswith("after 1 min: execution RUNNING") and seen == [True]
    assert not aws_watch.watched("aws-1")


def test_a_run_that_cannot_be_read_ends_the_watcher_at_once():
    said = []
    assert aws_watch.watch("aws-1", 30, read=lambda *args: None, say=said.append) == 1
    assert "cannot read the execution aws-1" in said[0] and not aws_watch.watched("aws-1")


def test_the_end_is_reported_only_with_its_last_lines_read():
    cloud = Cloud(events=[event(1, "a done: Done: 1 documents loaded")], unread_lines=2)
    code, said = run_watch(cloud)
    assert code == 0 and " done: " in said[0] and said[1].endswith("SUCCEEDED")


def test_reads_that_keep_failing_end_the_watcher():
    code, said = run_watch(Cloud(statuses=["RUNNING"], unread_lines=100))
    assert code == 1 and "could not be read 10 times in a row" in said[-1]


@contextlib.contextmanager
def watcher_of(run):
    """A live watcher of the run, as the lock it holds."""
    aws_watch.state_folder().mkdir(parents=True, exist_ok=True)
    with aws_watch.lock_path(run).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def test_a_second_watcher_of_a_run_is_refused():
    said = []
    with watcher_of("aws-1"):
        assert aws_watch.watch("aws-1", 30, read=Cloud(), say=said.append) == 1
        assert aws_watch.watched("aws-1")
    assert "already has a watcher" in said[0]


def verdict(cloud, given=None):
    out, err = io.StringIO(), io.StringIO()
    return aws_watch.hook(given or {}, read=cloud, out=out, err=err), out.getvalue(), err.getvalue()


def test_a_running_load_with_no_watcher_holds_the_turn_open_and_names_the_command():
    code, _, err = verdict(Cloud(running=["aws-1"]))
    assert code == 2 and "Load aws-1 is running with no watcher" in err and f'"{SCRIPT}" watch aws-1' in err


def test_the_turn_is_held_once_and_then_ends_with_a_notice():
    code, out, err = verdict(Cloud(running=["aws-1"]), {"stop_hook_active": True})
    assert code == 0 and err == "" and "still no watcher on aws-1" in json.loads(out)["systemMessage"]


def test_a_watched_load_and_no_load_let_the_turn_end():
    assert verdict(Cloud()) == (0, "", "")
    with watcher_of("aws-1"):
        assert verdict(Cloud(running=["aws-1"])) == (0, "", "")


def test_another_runs_watcher_and_an_ended_watcher_do_not_count():
    with watcher_of("aws-1-2"):
        assert verdict(Cloud(running=["aws-1"]))[0] == 2
    with watcher_of("aws-1"):
        pass  # its lock file stays, held by nobody
    assert aws_watch.lock_path("aws-1").exists() and verdict(Cloud(running=["aws-1"]))[0] == 2


def test_a_check_that_cannot_be_made_lets_the_turn_end_and_says_so():
    code, out, _ = verdict(lambda *args: None)
    assert code == 0 and "could not check AWS" in json.loads(out)["systemMessage"]


@pytest.mark.skipif(not Path(aws_watch.PYTHON).exists(), reason="the hook's Python is not on this machine")
def test_the_hook_runs_under_the_systems_python(tmp_path):
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "aws").write_text(f"""#!/bin/sh
case "$2" in
  list-state-machines) echo '["{MACHINE}"]' ;;
  list-executions) echo '["aws-1"]' ;;
esac
""")
    (fake / "aws").chmod(0o755)
    done = subprocess.run([aws_watch.PYTHON, "-I", str(SCRIPT), "hook"], input="{}", capture_output=True, text=True,
                          env={**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}"}, timeout=60)
    assert done.returncode == 2 and "aws-1" in done.stderr, done.stderr


OTHER = {"hooks": [{"type": "command", "command": "other-hook"}]}


def test_install_adds_the_hook_once_and_keeps_everything_else(tmp_path):
    settings = tmp_path / "settings.local.json"
    settings.write_text(json.dumps({"permissions": {"allow": ["Read"]}, "hooks": {"Stop": [OTHER], "PreToolUse": [OTHER]}}))
    aws_watch.set_hook(settings, True)
    aws_watch.set_hook(settings, True)
    held = json.loads(settings.read_text())
    commands = [one["command"] for entry in held["hooks"]["Stop"] for one in entry["hooks"]]
    assert commands == ["other-hook", f'test -f "{SCRIPT}" && {aws_watch.PYTHON} -I "{SCRIPT}" hook']
    assert held["permissions"] == {"allow": ["Read"]} and held["hooks"]["PreToolUse"] == [OTHER]


@pytest.mark.parametrize("before", [{"permissions": {"allow": ["Read"]}},
                                    {"hooks": {"Stop": [OTHER]}},
                                    {"hooks": {"PreToolUse": [OTHER]}}])
def test_remove_leaves_the_settings_as_they_were_before_install(tmp_path, before):
    settings = tmp_path / "settings.local.json"
    settings.write_text(json.dumps(before))
    aws_watch.set_hook(settings, True)
    aws_watch.set_hook(settings, False)
    assert json.loads(settings.read_text()) == before


def test_remove_keeps_another_hook_that_shares_the_entry_and_the_files_mode(tmp_path):
    settings = tmp_path / "settings.local.json"
    ours = {"type": "command", "command": aws_watch.hook_command()}
    settings.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [OTHER["hooks"][0], ours]}]}}))
    settings.chmod(0o600)
    link = tmp_path / "linked.json"
    link.symlink_to(settings)
    aws_watch.set_hook(link, False)
    assert json.loads(settings.read_text()) == {"hooks": {"Stop": [OTHER]}}
    assert link.is_symlink() and settings.stat().st_mode & 0o777 == 0o600


def test_the_installed_command_does_not_hold_a_turn_when_the_script_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(aws_watch, "SCRIPT", tmp_path / "gone" / "aws_watch.py")
    done = subprocess.run(["sh", "-c", aws_watch.hook_command()], input="{}", capture_output=True, text=True, timeout=60)
    assert done.returncode not in (0, 2)


def test_install_from_a_folder_that_is_no_project_root_is_refused(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(aws_watch, "in_linked_worktree", lambda path: False)
    with pytest.raises(SystemExit):
        aws_watch.main(["install"])
    assert not (tmp_path / ".claude").exists()
    (tmp_path / ".git").mkdir()
    assert aws_watch.main(["install"]) == 0 and (tmp_path / ".claude/settings.local.json").exists()


@pytest.mark.parametrize("git,refused", [("file", True), ("folder", False), ("none", False)])
def test_install_is_refused_from_a_linked_worktree(tmp_path, git, refused):
    root = tmp_path / "checkout"
    (root / "skills").mkdir(parents=True)
    if git == "file":
        (root / ".git").write_text("gitdir: elsewhere\n")
    elif git == "folder":
        (root / ".git").mkdir()
    assert aws_watch.in_linked_worktree(root / "skills/aws_watch.py") is refused
