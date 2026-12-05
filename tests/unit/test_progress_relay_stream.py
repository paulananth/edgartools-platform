"""The agent progress stream: the poll loop emits meaningful lines, stops on completion, and reports an unreadable run."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/load-monitoring/scripts"
sys.path.insert(0, str(SCRIPTS))
RUN_HASH = "5e09562eab856465261e35c5fbf0b4e0874cafa93c19e5729b225f3f6fbc453b"  # run_fingerprint("demo-run")


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


relay = load("progress_relay")


def reading(state="progressing", complete=0, done=1, attempt=1, run_hash=RUN_HASH, age=3):
    def sample(name, value, **labels):
        return {"metric": {"__name__": name, **labels}, "value": [0, str(value)]}

    counts = {"done": done, "progressing": int(state == "progressing"), "stalled": int(state == "stalled"),
              "waiting": 0, "failed": 0}
    return (200, {"status": "success", "data": {"result": [
        sample("load_monitor_up", 1),
        sample("load_monitor_snapshot_age_seconds", age),
        sample("load_monitor_run_info", 1, run_hash=run_hash),
        sample("load_subpipelines_total", 3),
        sample("load_complete", complete),
        *(sample("load_subpipelines", n, state=name) for name, n in counts.items()),
        sample("load_subpipeline_info", 1, lane="B", subpipeline="mastering", state=state, waits_for=""),
        sample("load_subpipeline_attempt", attempt, lane="B", subpipeline="mastering"),
        sample("load_subpipeline_bundles_completed", 2, lane="B", subpipeline="mastering"),
        sample("load_subpipeline_bundles_total", 100, lane="B", subpipeline="mastering"),
    ]}})


class Script:
    """Answers the poll loop with scripted readings; a sleep past the script fails the test instead of hanging."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.sleeps = 0

    def api(self, method, path):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def sleep(self, seconds):
        self.sleeps += 1
        assert self.answers, "the stream kept polling after the script ended"


def run_stream(answers, run="demo-run"):
    script, lines = Script(answers), []
    code = relay.stream(script.api, run, interval=1, emit=lines.append, sleep=script.sleep)
    return code, lines, script


def test_the_stream_reports_the_start_then_changes_and_stops_when_the_load_completes():
    code, lines, script = run_stream([
        reading(state="progressing"),
        reading(state="progressing"),  # nothing changed: no line
        reading(state="stalled", attempt=2),
        reading(state="done", complete=1, done=3),
    ])
    assert code == 0
    assert lines[0] == "LOAD_PROGRESS demo-run: 1/3 subpipelines complete; 1 active, 0 waiting, 0 failed; B/mastering bundles 2/100."
    assert lines[1] == ("LOAD_PROGRESS demo-run: B/mastering restarted (attempt 2); B/mastering stalled; "
                        "1/3 subpipelines complete; 1 active, 0 waiting, 0 failed.")
    assert lines[-1] == "LOAD_PROGRESS demo-run: COMPLETE — 3/3 subpipelines complete."
    assert len(lines) == 3
    assert script.sleeps == 3 and not script.answers


def test_the_stream_preserves_subpipeline_identity_when_the_exporter_changes_schema():
    status, old = reading()
    for sample in old["data"]["result"]:
        labels = sample["metric"]
        labels["__name__"] = labels["__name__"].replace("load_subpipeline", "load_step", 1)
        if "subpipeline" in labels:
            labels["step"] = labels.pop("subpipeline")

    code, lines, _ = run_stream([(status, old), reading(attempt=2), reading(complete=1, done=3)])
    assert code == 0
    assert "1/3 subpipelines complete" in lines[0] and "B/mastering bundles 2/100" in lines[0]
    assert "B/mastering restarted (attempt 2)" in lines[1]
    assert lines[-1] == "LOAD_PROGRESS demo-run: COMPLETE — 3/3 subpipelines complete."


def test_an_unreadable_run_is_reported_once_and_the_stream_recovers_when_monitoring_returns():
    code, lines, script = run_stream([
        reading(),
        OSError("connection refused"),
        OSError("connection refused"),
        reading(state="progressing", run_hash="someone-else"),  # a different run is being served
        reading(state="done", complete=1, done=3),
    ])
    assert code == 0
    unavailable = [line for line in lines if "status unavailable" in line]
    assert unavailable == ["LOAD_PROGRESS demo-run: status unavailable — Prometheus is unreachable."]
    assert lines[-1] == "LOAD_PROGRESS demo-run: COMPLETE — 3/3 subpipelines complete."


def test_a_stale_snapshot_is_not_reported_as_progress():
    code, lines, _ = run_stream([reading(age=600), reading(complete=1, done=3)])
    assert code == 0
    assert lines[0] == "LOAD_PROGRESS demo-run: status unavailable — the exporter snapshot is stale."
    assert lines[-1] == "LOAD_PROGRESS demo-run: COMPLETE — 3/3 subpipelines complete."


def test_the_stream_refuses_a_poll_interval_below_one_second():
    with pytest.raises(ValueError, match="at least one second"):
        relay.stream(lambda method, path: reading(), "demo-run", interval=0, emit=lambda line: None)


def test_the_stream_needs_a_run_label():
    with pytest.raises(ValueError, match="run label"):
        relay.ProgressRelay("")
