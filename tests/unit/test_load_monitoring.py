"""The load monitor: design tokens, exporter metrics, the dashboard built from them and the compose refusal."""
import importlib.util
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/load-monitoring/scripts"
sys.path.insert(0, str(SCRIPTS))
import dashboard  # noqa: E402
import design  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exporter, monitoring = load("exporter"), load("monitoring")
progress_relay = load("progress_relay")

SNAPSHOT = {
    "total": 3, "done": 1, "failed": 1, "writes": {"mdm": 900.0}, "lock_waiters": 1,
    "sessions": {"data": {"active": 2, "waiting_on_client": 5}},
    "machine": {"load": 4.0, "cores": 8, "memory_free": 0.2},
    "steps": [{"name": "a1", "lane": "1", "source": "alpha", "state": "done", "waits_for": []},
              {"name": 'b"1', "lane": "2", "source": "beta", "state": "progressing", "waits_for": ["a1"]},
              {"name": "c1", "lane": "3", "source": "alpha", "state": "failed", "waits_for": []}],
    "running": [{"name": 'b"1', "lane": "2", "attempt": 2, "workers": 2, "elapsed": 14.0, "bound": 300, "log_age": 3.0,
                 "cpu": 40.0, "memory_mb": 210.0, "store": "mdm", "rows_per_min": 900.0,
                 "kind": "stalled", "why": ["a", "b", "c", "d", 'the store reads the table from disk ("cache misses")']}]}


def test_every_state_has_one_code_and_not_running_or_complete_is_grey_running_orange_done_green_the_rest_red():
    names, codes, colours = zip(*[(n, c, k) for n, c, k, _ in design.STATES])
    assert len(set(names)) == len(set(codes)) == 7
    assert dict(zip(names, colours)) == {"waiting": "#8b949e", "progressing": "#e16f24", "done": "#2da44e",
                                         "failed": "#cf222e", "stalled": "#cf222e", "locked": "#cf222e", "complete": "#8b949e"}
    # Prometheus keeps the codes it stored: dropping `unclear` leaves code 2 unused, and no other state is renumbered (history would repaint)
    assert sorted(codes) == [0, 1, 3, 4, 5, 6, 7] and "unclear" not in names


def test_once_the_load_is_complete_every_step_is_grey_and_the_done_count_stays():
    text = exporter.render({**SNAPSHOT, "complete": True})
    assert 'load_subpipeline_state{source="alpha",subpipeline="a1"} 7' in text and 'load_subpipeline_state{source="alpha",subpipeline="c1"} 7' in text
    assert "load_complete 1" in text and 'load_subpipelines{state="done"} 1' in text
    running = exporter.render(SNAPSHOT)
    assert "load_complete 0" in running and 'load_subpipeline_state{source="alpha",subpipeline="a1"} 5' in running


def test_the_exporter_writes_a_code_per_step_and_a_count_per_state_zeros_included():
    text = exporter.render(SNAPSHOT)
    assert 'load_subpipeline_state{source="alpha",subpipeline="a1"} 5' in text and 'load_subpipeline_state{source="alpha",subpipeline="c1"} 6' in text
    for state in design.CODE:
        assert f'load_subpipelines{{state="{state}"}}' in text
    assert 'load_subpipelines{state="stalled"} 0' in text and "load_machine_load_per_core 0.5" in text
    assert 'load_subpipeline_attempt{lane="2",subpipeline="b\\"1"} 2' in text  # a quote in a label is escaped


def test_a_step_that_waits_carries_what_it_waits_for():
    assert 'load_subpipeline_info{lane="2",source="beta",subpipeline="b\\"1",state="progressing",waits_for="a1"} 1' in exporter.render(SNAPSHOT)


def test_lane_occupancy_counts_every_lane_held_subpipeline_and_none_once_the_load_is_complete():
    held = {"name": "unstarted", "lane": "4", "source": "beta", "state": "waiting", "waits_for": []}
    queued = {**held, "name": "queued", "lane": "-"}
    snapshot = {**SNAPSHOT, "steps": [*SNAPSHOT["steps"], held, queued]}

    def occupancy(reading):
        return {line for line in exporter.render(reading).splitlines() if line.startswith("load_lane_occupied{")}

    assert occupancy(snapshot) == {
        'load_lane_occupied{lane="2",source="beta",subpipeline="b\\"1"} 1',
        'load_lane_occupied{lane="4",source="beta",subpipeline="unstarted"} 1',
    }
    assert not occupancy({**snapshot, "complete": True})


def test_a_failed_reading_is_a_down_metric_not_a_crash():
    assert exporter.down() == "load_monitor_up 0\n"


def test_the_print_command_writes_one_reading_of_the_load(monkeypatch, capsys):
    class Jobs:
        def load_jobs(self):
            return []

        def status_inputs(self):
            return None, None, None

        def status_snapshot(self, steps, counted, reader_url, sample_seconds):
            return dict(SNAPSHOT)

        def worker_budget(self, steps, capacity):
            return {"workers": 8, "limit": "store"}

    monkeypatch.setattr(exporter, "jobs_module", Jobs)
    monkeypatch.setattr(sys, "argv", ["exporter.py", "print", "--run", "example"])
    assert exporter.main() == 0
    assert "load_monitor_up 1" in capsys.readouterr().out


def test_every_panel_says_what_it_shows_and_the_ones_with_data_share_one_source():
    panels = dashboard.build()["panels"]
    assert all(len(p["description"]) > 40 for p in panels)
    assert len({p["title"] for p in panels}) == len(panels)
    assert {p["datasource"]["uid"] for p in panels} == {dashboard.SOURCE["uid"]}


def test_the_lane_board_maps_every_state_to_its_token_colour():
    (lanes,) = [p for p in dashboard.build()["panels"] if p["title"] == "Lanes"]
    mapped = lanes["fieldConfig"]["defaults"]["mappings"][0]["options"]
    assert {v["text"]: v["color"] for v in mapped.values()} == {n: c for n, _, c, _ in design.STATES}
    assert all(meaning in lanes["description"] for *_, meaning in design.STATES)


def test_lanes_in_use_reads_occupancy_with_current_and_legacy_labels():
    panel = next(panel for panel in dashboard.build()["panels"] if panel["title"] == "Lanes in use now")
    (query,) = panel["targets"]
    assert query["instant"]
    assert 'load_lane_occupied{subpipeline!=""} @ end()' in query["expr"]
    assert 'load_lane_occupied{step!=""} @ end()' in query["expr"]


def test_thresholds_are_the_chains_own_limits():
    by_title = {p["title"]: p for p in dashboard.build()["panels"]}
    steps = lambda title: [s["value"] for s in by_title[title]["fieldConfig"]["defaults"]["thresholds"]["steps"]]
    assert steps("Lock waiters") == [None, *design.LOCK_WAITERS]
    assert steps("Memory free") == [None, *design.MEMORY_FREE]
    memory = [s["color"] for s in by_title["Memory free"]["fieldConfig"]["defaults"]["thresholds"]["steps"]]
    running = next(c for n, _, c, _ in design.STATES if n == "progressing")
    assert memory == ["#cf222e", "#d4a72c", "#2da44e"] and running not in memory
    log_age = next(o for o in by_title["Running now"]["fieldConfig"]["overrides"] if o["matcher"]["options"] == "Log age min")
    assert [s["value"] for s in log_age["properties"][0]["value"]["steps"]] == [None, *design.LOG_AGE_MINUTES]


def test_the_dashboard_is_code_in_eastern_time_with_restart_and_failure_marks():
    board = dashboard.build()
    assert board["editable"] is False and board["timezone"] == "America/New_York"
    assert {a["name"] for a in board["annotations"]["list"]} == {"Restarts", "Failures", "Load complete"}
    complete = next(a for a in board["annotations"]["list"] if a["name"] == "Load complete")
    assert "load_complete" in complete["expr"] and "{{subpipeline}}" not in complete["textFormat"]


def test_a_stale_or_checkout_bound_compose_file_is_refused():
    good = {"services": {"grafana": {"ports": [{"published": "3001"}]}, "prometheus": {"volumes": [{"type": "volume"}]}}}
    assert monitoring.problems_in(good) == []
    bad = {"services": {"grafana": {"ports": [{"published": "3000"}], "volumes": [{"type": "bind", "source": "/work/x"}]}}}
    assert len(monitoring.problems_in(bad)) == 2


def test_the_compose_file_mounts_nothing_from_the_checkout():
    text = (ROOT / "infra/monitoring/docker-compose.yml").read_text()
    assert "./" not in text.replace("# ", "") and "content: |" in text


def test_a_running_step_publishes_the_cause_its_five_whys_end_on_and_the_table_shows_it():
    text = exporter.render(SNAPSHOT)
    assert 'load_subpipeline_cause{lane="2",subpipeline="b\\"1",cause="the store reads the table from disk (\\"cache misses\\")"} 1' in text
    running = dashboard.running_table()
    assert any("load_subpipeline_cause" in t["expr"] for t in running["targets"])
    assert "Why" in str(running["transformations"])


def test_a_step_that_is_not_progressing_publishes_all_five_whys_and_a_panel_lists_them():
    text = exporter.render(SNAPSHOT)
    for number, words in enumerate(["a", "b", "c", "d"], 1):
        assert f'load_subpipeline_why{{lane="2",subpipeline="b\\"1",number="{number}",why="{words}"}} 1' in text
    healthy = {**SNAPSHOT, "running": [{**SNAPSHOT["running"][0], "kind": "progressing"}]}
    assert "load_subpipeline_why" not in exporter.render(healthy)  # a step that works has no whys to show
    panel = dashboard.whys_table()
    assert any("load_subpipeline_why" in t["expr"] for t in panel["targets"]) and "Because" in str(panel["transformations"])
    assert panel in dashboard.build()["panels"] and panel["description"]


def test_the_monitor_starts_no_host_exporter_while_the_pipelines_exporter_answers(monkeypatch):
    monkeypatch.setattr(monitoring, "exporter_pid", lambda: None)
    monkeypatch.setattr(monitoring, "exporter_answer", lambda: "up")
    monkeypatch.setattr(monitoring.subprocess, "Popen", lambda *a, **k: pytest.fail("a second exporter was started"))
    monitoring.start_exporter()


def test_the_monitor_starts_a_host_exporter_when_nothing_answers(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(monitoring, "exporter_pid", lambda: None)
    monkeypatch.setattr(monitoring, "exporter_answer", lambda: "not answering")
    monkeypatch.setattr(monitoring, "STATE", tmp_path)
    monkeypatch.setattr(monitoring, "PID", tmp_path / "exporter.pid")
    monkeypatch.setenv("RUN", "after-clear")
    monkeypatch.setattr(monitoring.subprocess, "Popen", lambda argv, **k: started.append(argv) or type("P", (), {"pid": 1})())
    monitoring.start_exporter()
    assert len(started) == 1 and started[0][-3:] == ["serve", "--run", "after-clear"]


def test_monitor_passes_the_selected_run_to_standalone_exporter(monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "argv", ["monitoring.py", "up", "--run", "after-clear"])
    monkeypatch.setattr(monitoring, "up", lambda run: seen.append(run) or 0)

    assert monitoring.main() == 0
    assert seen == ["after-clear"]


@pytest.mark.parametrize("command, answer", [("status", 0), ("stop", 1)])
def test_status_and_stop_commands_run_and_return_their_exit_code(monkeypatch, command, answer):
    ran = []
    monkeypatch.setattr(sys, "argv", ["monitoring.py", command])
    monkeypatch.setattr(monitoring, command, lambda: ran.append(command) or answer)

    assert monitoring.main() == answer
    assert ran == [command]


def test_exporter_passes_the_selected_run_to_load_status(monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "argv", ["exporter.py", "serve", "--run", "after-clear"])
    monkeypatch.setattr(exporter, "serve", lambda port, interval, sample, run: seen.append(run))

    assert exporter.main() == 0
    assert seen == ["after-clear"]


def test_the_exporter_shows_the_worker_limit_and_what_sets_it_beside_the_workers_running():
    """The monitor and data-operations share one limit: the workers the load may hold, what sets it, and what runs against it."""
    text = exporter.render({**SNAPSHOT, "budget": {"workers": 8, "limit": "memory"}})
    assert 'load_worker_budget{limit="memory"} 8' in text and "load_workers_running 2" in text
    assert "load_worker_budget" not in exporter.render(SNAPSHOT)  # a reading with no budget shows none, never a guess


def test_every_metric_a_panel_or_mark_reads_is_one_the_exporter_publishes():
    """A panel that reads a metric nobody publishes stays empty, and reads as a quiet load."""
    import re
    board = dashboard.build()
    queries = [t["expr"] for p in board["panels"] for t in p.get("targets", [])] + [a["expr"] for a in board["annotations"]["list"]]
    read = {name for q in queries for name in re.findall(r"\bload_[a-z_]+\b", q) if not name.startswith("load_step")}  # load_step_* names are read as fallbacks, built from the current names
    full = {**SNAPSHOT, "budget": {"workers": 8, "limit": "store"},
            "database": {"active": 3, "connections": 40, "max_connections": 100, "lock_waiters": 1, "longest_wait": 12.0}}
    published = set(re.findall(r"^(load_[a-z_]+)", exporter.render(full), re.M))
    assert read - published == set()


def test_the_exporter_publishes_the_machines_cores_and_the_databases_connections_locks_and_writes():
    database = {"active": 3, "connections": 40, "max_connections": 100, "lock_waiters": 1, "longest_wait": 12.0}
    text = exporter.render({**SNAPSHOT, "database": database})
    for line in ("load_machine_cores 8", "load_machine_load_per_core 0.5", "load_lock_waiters 1", 'load_store_rows_per_minute{store="mdm"} 900',
                 "load_database_connections 40", "load_database_max_connections 100", "load_database_active_sessions 3",
                 "load_database_longest_lock_wait_seconds 12"):
        assert line in text.splitlines(), line
    unread = exporter.render({**SNAPSHOT, "database": {}})  # a database that cannot be read shows nothing, never a zero
    assert "load_database_connections" not in unread and "load_lock_waiters" not in unread


def selected(link_url: str) -> str:
    from urllib.parse import parse_qs, urlparse
    return parse_qs(urlparse(link_url).query)["var-state"][0]


def test_a_tile_click_filters_the_lanes_to_the_states_it_counts():
    import re
    board = dashboard.build()
    by_title = {p["title"]: p for p in board["panels"]}
    (variable,) = [v for v in board["templating"]["list"] if v["name"] == "state"]
    offered = {o["value"] for o in variable["options"]}
    expected = {"Done": {"done"}, "Running": {"progressing", "stalled", "locked"},
                "Stalled or locked": {"stalled", "locked"}, "Failed": {"failed"}}
    for title, states in expected.items():
        (link,) = by_title[title]["fieldConfig"]["defaults"]["links"]
        pattern = selected(link["url"])
        assert pattern in offered
        assert {n for n, *_ in design.STATES if re.fullmatch(pattern, n)} == states
    every = next(o["value"] for o in variable["options"] if o["text"] == "All")
    assert {n for n, *_ in design.STATES if re.fullmatch(every, n)} == {n for n, *_ in design.STATES}
    assert variable["current"]["value"] == every



def run_in_prometheus(monkeypatch, tmp_path):
    """`compose exec ... prometheus <command>` run here, the target file being a file under tmp_path."""
    import subprocess
    from tests.support.patching import checked
    monkeypatch.setattr(monitoring, "TARGETS", str(tmp_path / "load.json"))

    def compose(*args, check=True):
        command = list(args[args.index("prometheus") + 1:])
        return subprocess.run(command, capture_output=True, text=True, check=check).stdout
    checked(monkeypatch, monitoring, "compose", compose)
    return tmp_path / "load.json"


def test_prometheus_reads_the_one_exporter_named_in_its_target_file(monkeypatch, tmp_path):
    import json
    targets = run_in_prometheus(monkeypatch, tmp_path)
    assert monitoring.current_target() == ""
    monitoring.set_target("192.0.2.10:9108")
    assert json.loads(targets.read_text()) == [{"targets": ["192.0.2.10:9108"], "labels": {"where": "aws"}}]
    assert monitoring.current_target() == "192.0.2.10:9108"
    monitoring.set_target(monitoring.LOCAL_TARGET)
    assert json.loads(targets.read_text()) == [{"targets": ["host.docker.internal:9108"], "labels": {"where": "local"}}]


def test_status_reads_an_aws_target_without_asking_for_the_macs_exporter(monkeypatch, tmp_path, capsys):
    from tests.support.patching import checked
    run_in_prometheus(monkeypatch, tmp_path)
    monitoring.set_target("192.0.2.10:9108")
    checked(monkeypatch, monitoring, "services", lambda: [{"Service": "prometheus", "State": "running", "Health": "healthy"}])
    checked(monkeypatch, monitoring, "exporter_answer", lambda: pytest.fail("the Mac's exporter was asked"))
    checked(monkeypatch, monitoring, "scrape_health", lambda: "up")
    checked(monkeypatch, monitoring, "api", lambda method, path, body=None: (200, {}))
    assert monitoring.status() == 0
    assert "a load task's on AWS: 192.0.2.10:9108" in capsys.readouterr().out


def prometheus_load_response(run_hash="5e09562eab856465261e35c5fbf0b4e0874cafa93c19e5729b225f3f6fbc453b",
                             state="progressing", bundles=2, complete=0, done=1, failed="failed",
                             bundle_total=100, attempt=1):
    def sample(name, value, **labels):
        return {"metric": {"__name__": name, **labels}, "value": [0, str(value)]}

    counts = {"done": done, "progressing": int(state == "progressing"),
              "stalled": int(state == "stalled"), "waiting": 0,
              "failed": int(failed == "failed")}
    return {"status": "success", "data": {"result": [
        sample("load_monitor_up", 1),
        sample("load_monitor_snapshot_age_seconds", 3),
        sample("load_monitor_run_info", 1, run_hash=run_hash),
        sample("load_subpipelines_total", 3),
        sample("load_complete", complete),
        *(sample("load_subpipelines", count, state=name) for name, count in counts.items()),
        sample("load_subpipeline_info", 1, lane="2", subpipeline="mastering", state=state, waits_for=""),
        sample("load_subpipeline_attempt", attempt, lane="2", subpipeline="mastering"),
        sample("load_subpipeline_bundles_completed", bundles, lane="2", subpipeline="mastering"),
        sample("load_subpipeline_bundles_total", bundle_total, lane="2", subpipeline="mastering"),
    ]}}


def test_prometheus_agent_relay_reports_initial_state_changes_and_no_poll_noise():
    relay = progress_relay.ProgressRelay("demo-run")
    first = progress_relay.parse_query_response(prometheus_load_response())
    assert relay.observe(first) == [
        "LOAD_PROGRESS demo-run: 1/3 subpipelines complete; 1 active, 0 waiting, 1 failed; 2/mastering bundles 2/100."
    ]
    assert relay.observe(first) == []

    changed = progress_relay.parse_query_response(
        prometheus_load_response(state="stalled", bundles=4, bundle_total=100, attempt=2))
    assert relay.observe(changed) == [
        "LOAD_PROGRESS demo-run: 2/mastering restarted (attempt 2); 2/mastering stalled; "
        "1/3 subpipelines complete; 1 active, 0 waiting, 1 failed."
    ]
    assert relay.observe(changed) == []
    advanced = progress_relay.parse_query_response(
        prometheus_load_response(state="stalled", bundles=7, bundle_total=100, attempt=2))
    assert relay.observe(advanced) == [
        "LOAD_PROGRESS demo-run: 2/mastering bundles 7/100; "
        "1/3 subpipelines complete; 1 active, 0 waiting, 1 failed."
    ]
    assert relay.observe(advanced) == []

    mismatched = progress_relay.parse_query_response(prometheus_load_response(run_hash="wrong-run"))
    assert relay.observe(mismatched) == [
        "LOAD_PROGRESS demo-run: status unavailable — Prometheus is not serving this run; refusing mismatched progress."
    ]
    assert relay.observe(advanced) == [
        "LOAD_PROGRESS demo-run: monitoring restored; 1/3 subpipelines complete; 1 active, 0 waiting, 1 failed; "
        "2/mastering bundles 7/100."
    ]

    complete = progress_relay.parse_query_response(
        prometheus_load_response(state="done", bundles=6, complete=1, done=3, failed="none"))
    assert relay.observe(complete) == ["LOAD_PROGRESS demo-run: COMPLETE — 3/3 subpipelines complete."]
    assert relay.observe(complete) == []


def test_exporter_publishes_run_fingerprint_and_measured_bundle_counts():
    row = {**SNAPSHOT["running"][0], "bundles": (4, 8)}
    text = exporter.render({**SNAPSHOT, "run": "demo-run", "running": [row]})
    assert 'load_monitor_run_info{run_hash="5e09562eab856465261e35c5fbf0b4e0874cafa93c19e5729b225f3f6fbc453b"} 1' in text
    assert 'load_subpipeline_bundles_completed{lane="2",subpipeline="b\\"1"} 4' in text
    assert 'load_subpipeline_bundles_total{lane="2",subpipeline="b\\"1"} 8' in text


def test_agent_relay_queries_the_existing_prometheus_datasource():
    called = []

    def api(method, path):
        called.append((method, path))
        return 200, prometheus_load_response()

    progress_relay.fetch_metrics(api)
    assert called[0][0] == "GET"
    assert called[0][1].startswith("/api/datasources/proxy/uid/prometheus/api/v1/query?")
    assert "%7B__name__%3D~%22load_." in called[0][1]


def run_start_hook(tmp_path, command, keeper_line=None):
    """Run the load-start hook with a home folder holding a stub keeper; returns the keeper's log text."""
    import json
    import subprocess

    root = Path(__file__).resolve().parents[2]
    if keeper_line is not None:
        keeper = tmp_path / ".local/share/edgartools/monitoring-stack/bin/monitor-when-loading.sh"
        keeper.parent.mkdir(parents=True)
        keeper.write_text(f'echo "{keeper_line}"\n')
    (tmp_path / ".local/state/edgartools").mkdir(parents=True)
    payload = json.dumps({"tool_input": {"command": command}})
    done = subprocess.run(["bash", str(root / "skills/load-monitoring/scripts/monitor_on_load_start.sh")], input=payload, text=True,
                          env={"HOME": str(tmp_path), "PATH": os.environ["PATH"]}, capture_output=True, check=False)
    assert done.returncode == 0
    log = tmp_path / ".local/state/edgartools/monitor-when-loading.log"
    for _ in range(50):
        if log.exists() and log.read_text():
            break
        time.sleep(0.1)
    return log.read_text() if log.exists() else ""


START = "aws stepfunctions start-execution --state-machine-arn arn:x:edgartools-prod-load-run --name n"


def test_starting_the_load_brings_the_monitor_up(tmp_path):
    assert "monitor up for r" in run_start_hook(tmp_path, START, "monitor up for r")


def test_the_project_settings_bring_the_monitor_up_for_any_session_that_starts_the_load(tmp_path):
    """The hook is the repo's own (`.claude/settings.json`), so no agent type or local setup decides whether the monitor comes up."""
    import json
    import subprocess

    root = Path(__file__).resolve().parents[2]
    settings = json.loads((root / ".claude/settings.json").read_text())
    entries = [h for e in settings.get("hooks", {}).get("PostToolUse", []) if e.get("matcher") == "Bash" for h in e["hooks"]]
    assert len(entries) == 1
    keeper = tmp_path / ".local/share/edgartools/monitoring-stack/bin/monitor-when-loading.sh"
    keeper.parent.mkdir(parents=True)
    keeper.write_text('echo "monitor up for r"\n')
    (tmp_path / ".local/state/edgartools").mkdir(parents=True)
    payload = json.dumps({"tool_input": {"command": START}})
    done = subprocess.run(["bash", "-c", entries[0]["command"]], input=payload, text=True, capture_output=True, check=False,
                          env={"HOME": str(tmp_path), "PATH": os.environ["PATH"], "CLAUDE_PROJECT_DIR": str(root)})
    assert done.returncode == 0
    log = tmp_path / ".local/state/edgartools/monitor-when-loading.log"
    for _ in range(50):
        if log.exists() and log.read_text():
            break
        time.sleep(0.1)
    assert "monitor up for r" in log.read_text()


def test_another_command_starts_no_monitor(tmp_path):
    assert run_start_hook(tmp_path, "ls", "monitor up for r") == ""


def test_the_installer_puts_the_keeper_and_its_launch_agent_in_the_home_folder(tmp_path):
    import subprocess

    root = Path(__file__).resolve().parents[2]
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "launchctl").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "launchctl").chmod(0o755)
    done = subprocess.run(["bash", str(root / "skills/load-monitoring/scripts/install_keeper.sh")], capture_output=True, text=True, check=False,
                          env={"HOME": str(tmp_path), "PATH": f"{stubs}:{os.environ['PATH']}"})
    assert done.returncode == 0, done.stderr
    keeper = tmp_path / ".local/share/edgartools/monitoring-stack/bin/monitor-when-loading.sh"
    assert os.access(keeper, os.X_OK)
    assert str(keeper) in (tmp_path / "Library/LaunchAgents/com.edgartools.monitor-when-loading.plist").read_text()
