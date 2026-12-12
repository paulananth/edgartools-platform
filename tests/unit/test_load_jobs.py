"""The load jobs names every target a store loads, each with the facts its target declares."""
import fcntl
import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from edgar_warehouse.rules import files
from tests.support.patching import checked

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("load_jobs", ROOT / "skills/data-operations/scripts/load_jobs.py")
chain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(chain)
chain.CAPTURES = str(ROOT / "tests/unit/no-captures")  # the real load jobs find no dated folder: none on this machine changes an answer
SUBPIPELINES = chain.load_jobs()
INFER = importlib.util.spec_from_file_location("infer_dependencies", ROOT / "skills/data-operations/scripts/infer_dependencies.py")
infer = importlib.util.module_from_spec(INFER)
INFER.loader.exec_module(infer)
INFERRED = infer.infer()
BY_NAME = {subpipeline["name"]: subpipeline for subpipeline in SUBPIPELINES}


def targets():
    """Each (source, target) that loads a capture; a target that only copies or fetches one is not loaded here."""
    return {(name, target): body for name in sorted(p.parent.name for p in (files.sources_root()).glob("*/source.yaml"))
            for target, body in (files.source(name).get("bookkeeping", {}).get("targets") or {}).items()
            if not {step["operation"] for step in body["steps"]} & {"artifact.copy", "provider.capture"}}


def test_subpipeline_names_are_unique_and_each_names_a_target_that_loads():
    names = [subpipeline["name"] for subpipeline in SUBPIPELINES]
    assert len(names) == len(set(names))
    assert {(s["source"], s["target"]) for s in SUBPIPELINES} <= set(targets())


def test_every_target_that_loads_a_capture_is_in_the_chain():
    assert set(targets()) <= {(s["source"], s["target"]) for s in SUBPIPELINES}


def test_a_later_delivery_of_one_source_carries_a_higher_revision():
    seen = {}
    for subpipeline in SUBPIPELINES:
        for one in chain.loads(subpipeline):
            if "revision" in one:
                seen.setdefault((subpipeline["source"], one["capture"].split("/")[0]), []).append((one["capture"], one["revision"]))
    for key, runs in seen.items():
        order = list(dict.fromkeys(runs))
        revisions = [r for _, r in order]
        assert revisions == sorted(set(revisions)), key


def test_the_arguments_follow_the_subpipeline():
    subpipeline = {"name": "x", "source": "s", "target": "t", "capture": "a/b", "workers": 2, "bundles": 3, "minutes": 5,
            "revision": 1, "capture_run": "label-x", "facts": {"run": "label-x"}}
    args = chain.arguments(subpipeline)
    assert args[:4] == ["--source", "s", "--target", "t"]
    assert args[args.index("--capture-run") + 1] == "label-x"
    assert args[args.index("--revision") + 1] == "1"
    assert args[args.index("--fact") + 1] == "run=label-x"


def test_the_run_label_is_no_input_of_a_load(monkeypatch):
    """A fact is part of what a file is processed under: a run label in one made a rerun under another label process
    every company document again, and the Stage refused the changed records under the same revision."""
    monkeypatch.setattr(chain, "RUN", "one-label")
    first = [chain.arguments(one) for subpipeline in chain.load_jobs() for one in chain.loads(subpipeline)]
    monkeypatch.setattr(chain, "RUN", "another-label")
    assert [chain.arguments(one) for subpipeline in chain.load_jobs() for one in chain.loads(subpipeline)] == first
    company = BY_NAME["company"]
    assert company["capture_run"] == "fresh-v1-company"  # the label the store's records were loaded under
    assert company["facts"]["capture_run"] == "fresh-v1-company" and company["facts"]["catalog_run"] == "fresh-v1-catalog"


def test_an_env_file_is_read_as_data(tmp_path):
    path = tmp_path / "worker.env"
    path.write_text("unset OTHER\nexport ONE='a b'\nTWO=plain\nexport THREE=\n# a comment\n")
    assert chain.load_env(path) == {"ONE": "a b", "TWO": "plain", "THREE": ""}


def test_no_subpipeline_names_a_lane_and_every_wait_is_for_a_subpipeline_that_exists():
    names = {subpipeline["name"] for subpipeline in SUBPIPELINES}
    for subpipeline in SUBPIPELINES:
        assert "lane" not in subpipeline, subpipeline["name"]
        assert set(subpipeline.get("waits_for") or []) <= names - {subpipeline["name"]}, subpipeline["name"]


def test_every_subpipeline_of_the_load_jobs_can_finish_with_none_waiting_on_itself():
    """A subpipeline runs once what it waits for is done: no two subpipelines wait on each other."""
    assert chain.wait_problems(SUBPIPELINES) == []

def test_the_chain_builds_the_derived_and_links_tables_once_after_the_loads():
    builds = sorted(f"{s}/{t}" for (s, t), body in targets().items()
                    if any((x.get("input") or {}).get("keys", {}).get("build") == "links" for x in body["steps"]))
    assert builds == []
    assert all("--defer-builds" in chain.arguments(one) for subpipeline in SUBPIPELINES for one in chain.loads(subpipeline))
    calls = []
    original = chain.run
    chain.run = lambda args, env, log=None: calls.append(args) or 0
    try:
        chain.finish({}, Path("/dev/null"))
    finally:
        chain.run = original
    assert calls == [["mdm", "build-lookups"], ["silver", "derive"], ["silver", "links"]]  # a silver row finds its master by a join: no master id is filled afterwards


@pytest.mark.parametrize("later, earlier", [
    ("openfigi-tickers", "openfigi-answers"), ("openfigi-registration-tickers", "openfigi-tickers"),
    ("nport-security-other-keys", "nport-security"), ("adv-fund-advisers", "adv-funds"), ("ownership-symbols", "ownership"),
    ("gleif", "gleif-pairs"), ("adv-funds", "adv-mastering"), ("nport-fund", "nport-registrant"), ("ncen-class", "ncen-fund"),
    ("ncen-director", "ncen-registrant"), ("ncen-compliance-officer", "ncen-registrant"), ("ncen-adviser", "ncen-registrant"),
])
def test_a_subpipeline_waits_for_the_subpipeline_of_its_providers_data_it_builds_on(later, earlier):
    assert earlier in BY_NAME[later]["waits_for"]


def test_no_subpipeline_asks_for_more_workers_than_the_largest_capacity_profile_carries():
    """A smaller profile clamps a subpipeline's workers at start (a medium task starts GLEIF at 4); none may exceed the largest."""
    largest = max(chain.workers_range(**profile)[1] for profile in chain.capacity_profiles().values())
    counts = {subpipeline["name"]: subpipeline["workers"] for subpipeline in SUBPIPELINES}
    assert min(counts.values()) >= 1 and max(counts.values()) <= largest, (counts, largest)


def test_a_subpipeline_waits_for_what_another_lane_has_done(tmp_path):
    state = tmp_path / "state.log"
    state.write_text("11-15 14:00:00 ET alpha done: x\n11-15 14:01:00 ET beta attempt 1 start\n")
    assert chain.done_subpipelines(state) == {"alpha"}
    assert chain.done_subpipelines(tmp_path / "none.log") == set()


def key(subpipeline):
    return f"{subpipeline['source']}/{subpipeline['target']}"


def ancestors(name):
    """Every subpipeline that must be done before this one: what it waits for, and what that waits for."""
    before = {subpipeline["name"]: set(subpipeline.get("waits_for") or []) for subpipeline in SUBPIPELINES}
    found, todo = set(), [name]
    while todo:
        for earlier in before[todo.pop()]:
            if earlier not in found:
                found.add(earlier)
                todo.append(earlier)
    return found


def provider_data(subpipeline):
    """The provider's data a subpipeline reads: the first two parts of its source name."""
    return subpipeline["source"].split(".")[:2]


def subpipelines_of(source):
    """The load jobs of one source that master (a target with a kind of its own)."""
    return [s["name"] for s in SUBPIPELINES if s["source"] == source and INFERRED[key(s)]["kinds"]]


def test_a_load_follows_the_sources_its_rules_prefer():
    for subpipeline in SUBPIPELINES:
        item = INFERRED[key(subpipeline)]
        wanted = set(item["prefer_after"])
        for source in wanted - {subpipeline["source"]}:
            assert set(subpipelines_of(source)) <= ancestors(subpipeline["name"]), (subpipeline["name"], source)


def test_every_wait_is_explained_by_what_the_rules_declare():
    """A wait is a source the rules prefer first, or an earlier subpipeline of the same provider's data."""
    for subpipeline in SUBPIPELINES:
        item = INFERRED[key(subpipeline)]
        for waited in subpipeline.get("waits_for") or []:
            other = BY_NAME[waited]
            assert other["source"] in item["prefer_after"] or provider_data(other) == provider_data(subpipeline), (subpipeline["name"], waited)


@pytest.mark.parametrize("rules_key", ["subpipelines", "steps"])
def test_a_subpipeline_takes_the_chains_defaults_for_what_it_does_not_say(tmp_path, rules_key):
    path = tmp_path / "chain.yaml"
    path.write_text(yaml.safe_dump({"defaults": {"workers": 2, "bundles": 1}, "capture_label": "l", rules_key: [
        {"name": "plain", "minutes": 60}, {"name": "sized", "minutes": 60, "workers": 8}]}))

    assert [(s["name"], s["workers"], s["bundles"]) for s in chain.load_jobs(path)] == [("plain", 2, 1), ("sized", 8, 1)]


def test_every_subpipeline_of_the_chain_has_its_sizes():
    assert all(type(subpipeline[size]) is int and subpipeline[size] >= 1 for subpipeline in SUBPIPELINES for size in ("workers", "bundles", "attempts"))


@pytest.fixture(autouse=True)
def _no_database(monkeypatch):
    """No test reads a real database."""
    monkeypatch.setattr(chain, "database_load", lambda reader_url: None)


def _subpipeline(name, minutes=60, waits=(), source=None, target="mastering"):
    return {"name": name, "minutes": minutes, "waits_for": list(waits), "source": source or name,
            "target": target, "workers": 1}


def test_every_subpipeline_whose_waits_are_done_is_ready_whatever_its_place_in_the_file():
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1", waits=["a1"])]
    assert chain.ready(subpipelines, done=set(), running=set(), failed=set(), free=5) == ["a1", "a2"]
    assert chain.ready(subpipelines, done={"a1"}, running=set(), failed=set(), free=5) == ["a2", "b1"]
    assert chain.ready(subpipelines, done={"a1"}, running={"a2"}, failed=set(), free=5) == ["b1"]


def test_the_longest_subpipeline_starts_first_and_free_slots_bound_how_many_start():
    subpipelines = [_subpipeline("short", minutes=10), _subpipeline("long", minutes=400), _subpipeline("mid", minutes=90)]
    assert chain.ready(subpipelines, set(), set(), set(), free=2) == ["long", "mid"]
    assert chain.ready(subpipelines, set(), set(), set(), free=0) == []


def test_two_loads_of_one_source_and_target_never_start_together():
    subpipelines = [_subpipeline("x1", source="one"), _subpipeline("x2", source="one"), _subpipeline("y", source="two")]
    assert chain.ready(subpipelines, set(), running=set(), failed=set(), free=5) == ["x1", "y"]
    assert chain.ready(subpipelines, set(), running={"x1"}, failed=set(), free=5) == ["y"]  # x2 waits for x1's source and target


def test_a_failed_subpipeline_blocks_whatever_waits_for_it_but_nothing_else():
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1", waits=["a1"]), _subpipeline("c1")]
    assert chain.ready(subpipelines, done=set(), running=set(), failed={"a1"}, free=5) == ["a2", "c1"]


def test_a_failure_blocks_everything_that_waits_on_it_however_far():
    subpipelines = [_subpipeline("a1"), _subpipeline("a2", waits=["a1"]), _subpipeline("a3", waits=["a2"]), _subpipeline("b1")]
    assert chain.ready(subpipelines, done=set(), running=set(), failed={"a1"}, free=5) == ["b1"]
    assert chain.blocked(subpipelines, failed={"a1"}) == {"a2", "a3"}


def test_a_load_already_running_outside_the_scheduler_keeps_its_source_and_target_busy():
    subpipelines = [_subpipeline("x1", source="one"), _subpipeline("y", source="two")]
    assert chain.ready(subpipelines, set(), running=set(), failed=set(), free=5, busy={("one", "mastering")}) == ["y"]


def test_swap_used_is_read_from_the_systems_report():
    swap = "total = 9216.00M  used = 5751.50M  free = 1416.50M  (encrypted)"
    assert chain.swap_fraction(swap) == 5751.5 / 9216
    assert chain.swap_fraction("not a reading") is None



class _Child:
    """A started subpipeline that has already ended with `code`."""

    def __init__(self, code):
        self.returncode = code

    def poll(self):
        return self.returncode


def _scheduler(monkeypatch, tmp_path, outcomes):
    """Run `auto` with each subpipeline ending as `outcomes` says (a subpipeline done writes the line the state file holds)."""
    state = tmp_path / "state.log"
    started = []

    def popen(command, **_):
        name = command[command.index("--only") + 1]
        started.append(name)
        if outcomes[name] == 0:
            with state.open("a") as handle:
                handle.write(f"11-18 07:00:00 ET {name} done: Done\n")
        return _Child(outcomes[name])

    monkeypatch.setattr(chain.subprocess, "Popen", popen)
    monkeypatch.setattr(chain, "external_loads", lambda: set())
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    monkeypatch.setattr(chain.time, "sleep", lambda _: None)
    monkeypatch.setattr(chain, "note", lambda message, path: None)
    return state, started


def test_the_scheduler_starts_each_subpipeline_when_its_lane_is_free_and_ends_when_all_are_done(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1", waits=["a1"])]
    state, started = _scheduler(monkeypatch, tmp_path, {"a1": 0, "a2": 0, "b1": 0})
    assert chain.auto(subpipelines, state, slots=2) == 0
    assert started.index("a1") < started.index("a2") and started.index("a1") < started.index("b1")
    assert sorted(started) == ["a1", "a2", "b1"]


def test_the_scheduler_stops_on_a_cycle_of_waits_instead_of_sleeping_forever(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1", waits=["b1"]), _subpipeline("b1", waits=["a1"])]
    state, started = _scheduler(monkeypatch, tmp_path, {"a1": 0, "b1": 0})
    assert chain.auto(subpipelines, state, slots=2) == 1
    assert started == []


def test_the_loads_running_on_the_machine_are_read_from_their_command_lines(monkeypatch):
    listing = ("/x/.venv/bin/python edgar-warehouse load --source one --target mastering --capture /c\n"
               "/bin/sh something else\n"
               "uv run edgar-warehouse load --source two --target silver --workers 2\n")
    monkeypatch.setattr(chain.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": listing})())
    assert chain.external_loads() == {("one", "mastering"), ("two", "silver")}


def test_the_scheduler_carries_on_past_a_failed_subpipeline_and_stops_when_only_blocked_subpipelines_remain(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1"), _subpipeline("a2", waits=["a1"]), _subpipeline("c1")]
    state, started = _scheduler(monkeypatch, tmp_path, {"a1": 1, "a2": 0, "c1": 0})
    assert chain.auto(subpipelines, state, slots=2) == 1
    assert sorted(started) == ["a1", "c1"]  # a2 waits on the failed a1 and never starts


def test_a_short_subpipeline_that_gates_a_long_tail_starts_before_a_longer_subpipeline_that_gates_nothing():
    subpipelines = [_subpipeline("gate", minutes=10), _subpipeline("tail", minutes=300, waits=["gate"]),
             _subpipeline("alone", minutes=120)]
    assert chain.chain_length(subpipelines) == {"gate": 310, "tail": 300, "alone": 120}
    assert chain.ready(subpipelines, set(), set(), set(), free=1) == ["gate"]


def test_a_failure_with_low_headroom_does_not_stop_the_scheduler_while_a_subpipeline_can_still_start(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("c1")]
    state, started = _scheduler(monkeypatch, tmp_path, {"a1": 1, "a2": 0, "c1": 0})
    readings = iter(["ok", "high", "high", "ok", "ok", "ok", "ok", "ok", "ok"])
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: next(readings))
    assert chain.auto(subpipelines, state, slots=2) == 1
    assert "c1" in started  # the machine was too busy for two cycles, and the chain waited rather than stopping


def test_compute_pressure_is_low_ok_or_high_and_relaxes_when_the_run_is_behind():
    assert chain.pressure(load=3.0, cores=8, swap_used=0.2) == "low"
    assert chain.pressure(load=7.0, cores=8, swap_used=0.2) == "ok"
    assert chain.pressure(load=13.0, cores=8, swap_used=0.2) == "high"  # over 1.5 x the cores
    assert chain.pressure(load=2.0, cores=8, swap_used=0.8) == "high"  # swap over 75%
    assert chain.pressure(load=13.0, cores=8, swap_used=0.8, relaxed=True) == "ok"  # behind: up to 2 x cores, 90% swap
    assert chain.pressure(load=17.0, cores=8, swap_used=0.2, relaxed=True) == "high"


EVERY = {name: (2, 8) for name in ("long", "mid", "short")}


def test_a_run_is_behind_when_more_of_the_window_is_used_than_of_the_work_done():
    assert not chain.behind(elapsed=30, window=120, done=300, total=1000)  # 25% of the time, 30% of the work
    assert not chain.behind(elapsed=36, window=120, done=200, total=1000)  # 30% against 20%: within a tenth
    assert chain.behind(elapsed=60, window=120, done=200, total=1000)  # half the time, a fifth of the work


class _Live(_Child):
    """A started subpipeline that keeps running until it is told to stop."""

    def __init__(self, command):
        super().__init__(None)
        self.pid, self.command = id(self) % 90000 + 1000, command

    def wait(self, timeout=None):
        self.returncode = -15


class _Ended(Exception):
    """The test's own end for a run whose children never finish."""


def _timed(monkeypatch, tmp_path, subpipelines, ticks, cycles=40):
    """`auto` with children that never end by themselves and a clock that moves `ticks` minutes a cycle, for `cycles` cycles."""
    state = tmp_path / "state.log"
    started, killed = [], []
    now = {"t": chain.datetime(2026, 11, 18, 8, 0, tzinfo=chain.ZoneInfo("America/New_York"))}
    cycle = {"n": 0}

    def popen(command, **_):
        child = _Live(command)
        started.append((command[command.index("--only") + 1], int(command[command.index("--workers") + 1])))
        return child

    def sleep(_):
        now["t"] += chain.timedelta(minutes=ticks)
        cycle["n"] += 1
        if cycle["n"] > cycles:
            raise _Ended()

    monkeypatch.setattr(chain.subprocess, "Popen", popen)
    monkeypatch.setattr(chain.os, "killpg", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(chain, "external_loads", lambda: set())
    monkeypatch.setattr(chain, "clock", lambda: now["t"])
    monkeypatch.setattr(chain.time, "sleep", sleep)
    monkeypatch.setattr(chain, "note", lambda message, path: None)
    return state, started, killed, now


def _run_auto(*args, **kwargs):
    """`auto` until the test's cycles end."""
    try:
        return chain.auto(*args, **kwargs)
    except _Ended:
        return None


def test_a_deadline_is_reported_as_missed_once_and_never_stops_a_load(monkeypatch, tmp_path):
    """Operator, 2026-11-18, after a deadline stopped four running subpipelines that had hours of work in them: "Deadline must not
    stop loading". The deadline holds the run to its schedule and reports the miss; the loads go on."""
    subpipelines = [_subpipeline("a1", minutes=600), _subpipeline("b1", minutes=600)]
    state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=30, cycles=12)
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    notes = []
    monkeypatch.setattr(chain, "note", lambda message, path: notes.append(message))
    assert _run_auto(subpipelines, state, slots=2, deadline=now["t"] + chain.timedelta(minutes=90)) is None  # still going: the test ended it
    assert killed == [] and [name for name, _ in started] == ["a1", "b1"]  # nothing was stopped, six hours on
    missed = [m for m in notes if "deadline" in m and "passed" in m]
    assert len(missed) == 1 and "still loading" in missed[0] and "a1" in missed[0]  # said once, naming what is left


def test_a_run_that_finishes_after_its_deadline_says_by_how_much(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1", minutes=60)]
    state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=30, cycles=12)
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    notes = []
    monkeypatch.setattr(chain, "note", lambda message, path: notes.append(message))
    deadline = now["t"] + chain.timedelta(minutes=90)
    finished_at = deadline + chain.timedelta(minutes=60)  # a multiple of the 30-minute cycle
    monkeypatch.setattr(chain, "done_subpipelines", lambda path: {"a1"} if now["t"] >= finished_at else set())
    assert _run_auto(subpipelines, state, slots=2, deadline=deadline) == 0
    assert any("60 min after the deadline" in m for m in notes) and killed == []


def test_a_run_that_finishes_in_the_first_cycle_past_its_deadline_still_says_so(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1", minutes=60)]
    state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=30, cycles=12)
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    notes = []
    monkeypatch.setattr(chain, "note", lambda message, path: notes.append(message))
    deadline = now["t"] + chain.timedelta(minutes=30)
    monkeypatch.setattr(chain, "done_subpipelines", lambda path: {"a1"} if now["t"] > deadline else set())  # done the cycle the deadline passes
    assert _run_auto(subpipelines, state, slots=2, deadline=deadline) == 0
    assert any("after the deadline" in m for m in notes)


def test_a_window_that_has_run_out_or_never_was_is_behind():
    assert chain.behind(elapsed=7200, window=-3600, done=0, total=100)  # the deadline had passed at launch
    assert chain.behind(elapsed=7200, window=0, done=100, total=100)
    assert not chain.behind(elapsed=0, window=3600, done=0, total=100)


def _paced(monkeypatch, started, now, per_worker=None, flat=None, total=149):
    """Each subpipeline's log as its bundles complete: a minute's rate from its latest worker count (`per_worker` for each worker) or a flat
    rate, counted from its latest start (an attempt's own bundles, as a real log shows them)."""
    mark = {"len": 0, "at": now["t"]}

    def text(name):
        if len(started) != mark["len"]:
            mark.update(len=len(started), at=now["t"])
        minutes = (now["t"] - mark["at"]).total_seconds() / 60
        rate = flat if flat is not None else per_worker * started[-1][1]
        done = int(minutes * rate)
        lines = [f"x silver: {total} documents in {total} bundles"]
        for i in range(1, done + 1):
            lines += [f"Bundle {i}/{total}: 512 of 512 documents to load", f"  run b{i} complete in 1.0 min"]
        lines.append(f"Bundle {done + 1}/{total}: 512 of 512 documents to load")
        return "\n".join(lines) + "\n"
    monkeypatch.setattr(chain, "subpipeline_log_text", text)


def test_the_database_is_pressed_by_lock_waits_or_by_connections_and_pressure_takes_the_worse():
    ok = {"active": 4, "connections": 20, "max_connections": 100, "lock_waiters": 0, "longest_wait": 0.0}
    assert chain.db_level(**ok) == "ok"
    assert chain.db_level(**{**ok, "lock_waiters": 3}) == "high"
    assert chain.db_level(**{**ok, "lock_waiters": 1, "longest_wait": 75.0}) == "high"
    assert chain.db_level(**{**ok, "connections": 80}) == "high"
    assert chain.worst("low", "high") == "high" and chain.worst("high", "ok") == "high"
    assert chain.worst("low", "ok") == "low" and chain.worst("ok", "ok") == "ok"
    assert chain.database_load(None) is None


STATE = """11-18 06:33:30 ET a1 attempt 1 start
11-18 06:43:30 ET a1 done: Done
11-18 06:43:31 ET a2 attempt 1 start
11-18 07:13:31 ET a2 attempt 1 stopped rc=1: x
11-18 07:13:32 ET a2 attempt 2 start
11-18 07:23:31 ET a2 done: Done
"""


def test_a_subpipelines_measured_time_runs_from_its_first_start_to_its_done_line():
    assert chain.measured(STATE) == {"a1": 10.0, "a2": 40.0}


def test_a_subpipeline_not_done_is_estimated_from_how_fast_the_done_ones_ran_against_their_bounds():
    subpipelines = [_subpipeline("a1", minutes=100), _subpipeline("a2", minutes=200), _subpipeline("b1", minutes=400)]
    estimate = chain.estimates(subpipelines, {"a1": 10.0, "a2": 40.0})
    assert estimate["a1"] == 10.0 and estimate["a2"] == 40.0  # what ran
    assert estimate["b1"] == pytest.approx(400 * 0.15)  # the median of 10/100 and 40/200 is 0.15 of the bound
    assert chain.estimates(subpipelines, {})["b1"] == 400  # nothing measured: the bound


def test_the_projected_finish_is_the_longest_chain_left_less_what_a_running_subpipeline_has_done():
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1")]
    estimate = {"a1": 10.0, "a2": 40.0, "b1": 100.0}
    assert chain.remaining(subpipelines, done=set(), running={}, estimate=estimate) == 100.0  # b1 alone is longer than a1+a2
    assert chain.remaining(subpipelines, done={"a1"}, running={"b1": 70.0}, estimate=estimate) == 40.0  # b1 has 30 left, a2 40
    assert chain.remaining(subpipelines, done={"a1", "a2", "b1"}, running={}, estimate=estimate) == 0.0
    # b1 is 150 minutes in against an estimate of 100 and a bound of 400 (the `_subpipeline` default is 60: give it its own)
    subpipelines[2]["minutes"] = 400
    assert chain.remaining(subpipelines, done={"a1", "a2"}, running={"b1": 150.0}, estimate=estimate) == 250.0  # its bound, less used


def test_priority_uses_the_measured_time_when_it_is_given():
    subpipelines = [_subpipeline("short_bound", minutes=10), _subpipeline("long_bound", minutes=500)]
    assert chain.chain_length(subpipelines)["long_bound"] == 500
    assert chain.chain_length(subpipelines, {"short_bound": 300.0, "long_bound": 20.0}) == {"short_bound": 300.0, "long_bound": 20.0}


def completing_log():
    """A subpipeline log that has just completed one more bundle each time it is read: every reading is a bundle boundary."""
    done = itertools.count(1)
    return lambda name: LOG + "".join(f"  run x{i} complete in 1.0 min\n" for i in range(next(done)))


LOG = """Delivery of 2026-06-30, read from the capture: revision 1
ipo silver: 149 documents in 149 bundles, 1 at once
Bundle 1/149: 512 of 512 documents to load
  run a complete in 1.6 min
Bundle 2/149: 512 of 512 documents to load
  run b complete in 1.4 min
Bundle 3/149: 512 of 512 documents to load
"""


def test_a_multi_bundle_logs_progress_is_the_bundles_it_has_completed_of_the_total():
    assert chain.bundle_progress(LOG) == (2, 149)
    assert chain.bundle_progress("gleif mastering: 1 documents in 1 bundles\nBundle 1/1: 1 of 1 documents to load\n") == (0, 1)
    assert chain.bundle_progress("") is None


def test_the_minutes_left_follow_the_rate_so_far_and_are_unknown_before_one_bundle_is_done():
    assert chain.minutes_left(done=2, total=149, elapsed=10.0, ran=2) == 735.0  # five minutes a bundle, 147 to go
    assert chain.minutes_left(done=0, total=149, elapsed=10.0, ran=0) is None
    assert chain.minutes_left(done=149, total=149, elapsed=700.0, ran=149) == 0.0
    assert chain.minutes_left(done=120, total=149, elapsed=7.0, ran=0) is None  # nothing run yet this attempt: no rate


LOCK_WAITING = {"active": 1, "idle_in_transaction": 0, "lock_waiting": 1, "changed_min": 0.1, "statement": "update silver.t", "wait": "Lock:transactionid"}


def test_a_subpipeline_is_progressing_waiting_on_locks_or_possibly_stalled_by_its_own_evidence():
    busy = {"elapsed": 30.0, "bound": 480, "log_age": 40.0, "cpu": 85.0, "lock_waiters": 0}
    assert chain.verdict(**busy).startswith("progressing")
    assert chain.verdict(**{**busy, "cpu": 0.0}).startswith("no sign of work")  # silent log too
    assert chain.verdict(**{**busy, "cpu": 0.0, "log_age": 2.0}).startswith("progressing")  # log moved
    assert chain.verdict(**{**busy, "lock_waiters": 3}).startswith("progressing")  # the store's waiters are a neighbour's, not this subpipeline's
    assert chain.verdict(**{**busy, "lock_waiters": 3}, evidence=LOCK_WAITING).startswith("waiting on database locks")
    assert "past its bound of 480 min" in chain.verdict(**{**busy, "elapsed": 500.0})


def test_the_database_writes_a_minute_come_from_two_cumulative_counts():
    assert chain.writes_per_minute({"mdm": 1000, "silver": 50}, {"mdm": 1500, "silver": 50}, seconds=30.0) == {"mdm": 1000.0, "silver": 0.0}
    assert chain.writes_per_minute({"mdm": 10}, {}, seconds=30.0) == {"mdm": 0.0}


def test_cpu_percent_comes_from_the_cpu_time_used_in_the_window_not_a_lifetime_average():
    assert chain.cpu_seconds("0:00.50\n1:02.25\n") == 62.75
    assert chain.cpu_seconds("1:01:01.5") == 3661.5
    assert chain.cpu_percent(before=100.0, after=118.0, seconds=20.0) == 90.0
    assert chain.cpu_percent(before=100.0, after=100.0, seconds=20.0) == 0.0


def test_a_subpipeline_is_judged_by_the_store_it_writes_and_one_waiting_session_is_not_a_lock_problem():
    assert chain.store_of("silver") == "silver" and chain.store_of("mastering") == "mdm" and chain.store_of("custodians") == "mdm"
    busy = {"elapsed": 30.0, "bound": 480, "log_age": 40.0, "cpu": 0.0}
    assert chain.verdict(**busy, lock_waiters=1).startswith("no sign of work")  # one waiter is normal
    assert chain.verdict(**busy, lock_waiters=3).startswith("no sign of work")  # three waiters elsewhere do not lock this subpipeline
    assert chain.verdict(**busy, lock_waiters=3, evidence=LOCK_WAITING).startswith("waiting on database locks")
    assert chain.verdict(**busy, lock_waiters=1, evidence=LOCK_WAITING).startswith("waiting on database locks") is False


def test_a_subpipeline_that_cannot_finish_in_the_attempts_it_has_left_says_so():
    assert chain.outlook(left=252.0, elapsed=22.0, bound=60, attempt=2, attempts=3) == \
        "needs about 252 min but has 98 min left in its 1 remaining attempts: raise its workers or its minutes"
    assert chain.outlook(left=30.0, elapsed=22.0, bound=60, attempt=2, attempts=3) == ""
    assert chain.outlook(left=None, elapsed=22.0, bound=60, attempt=2, attempts=3) == ""


def test_a_stores_sessions_are_counted_by_what_they_wait_for_and_mostly_waiting_on_the_client_means_client_bound():
    rows = [("mdm", "active", 3), ("mdm", "idle", 29), ("mdm", "idle in transaction", 5), ("silver", "active", 4),
            ("silver", "idle", 1)]
    summary = chain.session_summary(rows)
    assert summary["mdm"] == {"active": 3, "waiting_on_client": 34}  # idle and idle in transaction both wait on the client
    assert chain.session_note("mdm", summary["mdm"]) == "mdm: 3 sessions working, 34 waiting on the client: client-bound, not the database"
    assert chain.session_note("silver", summary["silver"]) == "silver: 4 sessions working, 1 waiting on the client"
    assert chain.session_summary([]) == {}


def test_a_verdict_never_says_unclear_whatever_the_store_shares():
    quiet = dict(elapsed=120.0, bound=480, log_age=120.0, cpu=0.0, lock_waiters=0)
    assert chain.verdict(**quiet, evidence=None).startswith("no sign of work")
    working = {"active": 1, "idle_in_transaction": 0, "changed_min": 0.03, "statement": "insert silver.t", "wait": "IO:DataFileRead"}
    assert chain.verdict(**quiet, evidence=working).startswith("past its bound of 480 min") is False
    assert "progressing" in chain.verdict(**quiet, evidence=working)


RESUMED = """Bundle 1/149: all 512 documents already loaded
Bundle 2/149: all 512 documents already loaded
Bundle 3/149: 512 of 512 documents to load
  run c complete in 1.5 min
Bundle 4/149: 512 of 512 documents to load
"""


def test_bundles_already_loaded_by_an_earlier_attempt_count_as_done():
    assert chain.bundle_progress(RESUMED) == (3, 149)  # two skipped and one completed
    assert chain.bundles_run(RESUMED) == 1  # only the completed one took this attempt's time
    # the rate is this attempt's minutes over the bundles it ran, never over the ones it skipped
    assert chain.minutes_left(done=3, total=149, elapsed=4.5, ran=1) == 657.0


def test_a_store_is_client_bound_when_more_than_half_its_sessions_wait_on_the_client():
    assert chain.session_note("mdm", {"active": 10, "waiting_on_client": 30}).endswith("client-bound, not the database")
    assert chain.session_note("mdm", {"active": 10, "waiting_on_client": 11}).endswith("client-bound, not the database")
    assert not chain.session_note("mdm", {"active": 10, "waiting_on_client": 9}).endswith("not the database")


def test_cpu_over_the_window_counts_only_processes_present_in_both_readings():
    assert chain.window_cpu({1: 100.0, 2: 50.0}, {1: 118.0, 2: 50.0, 3: 9000.0}) == 18.0  # pid 3 began in the window
    assert chain.window_cpu({}, {1: 5.0}) == 0.0


def test_only_a_chain_loads_own_processes_are_matched_by_command_line():
    assert chain.is_load_process("/x/python -c from edgar_warehouse.cli import main; ... rules run --source gleif --target mastering", "gleif", "mastering")
    assert chain.is_load_process("uv run --no-sync edgar-warehouse load --source gleif --target mastering --capture /c", "gleif", "mastering")
    assert not chain.is_load_process("vim --source gleif --target mastering", "gleif", "mastering")  # not the platform's
    assert not chain.is_load_process("edgar-warehouse load --source gleif --target silver", "gleif", "mastering")


def test_a_workers_range_follows_the_tasks_memory_and_vcpus_not_a_fixed_two_to_eight():
    """A worker is sized at half a gigabyte, and a vCPU carries four workers that wait on the database."""
    assert chain.workers_range(vcpu=0.5, memory_gb=1) == (1, 2)  # an AWS small task
    assert chain.workers_range(vcpu=1, memory_gb=4) == (1, 4)  # medium: four vCPU-shares of workers, memory for eight
    assert chain.workers_range(vcpu=2, memory_gb=8) == (1, 8)  # large
    assert chain.workers_range(vcpu=16, memory_gb=64) == (1, 64)  # a bigger task goes past eight
    assert chain.workers_range(vcpu=0.25, memory_gb=0.25) == (1, 1)  # never below one


def test_the_chain_file_names_the_aws_task_sizes_the_state_machines_run_on():
    profiles = chain.capacity_profiles()
    assert profiles["aws-small"] == {"vcpu": 0.5, "memory_gb": 1}
    assert profiles["aws-medium"] == {"vcpu": 1, "memory_gb": 4}
    assert profiles["aws-large"] == {"vcpu": 2, "memory_gb": 8}


def test_a_capacity_name_gives_its_bounds_and_the_machine_gives_its_own(monkeypatch):
    assert chain.bounds_for("aws-large") == (1, 8)
    assert chain.bounds_for("aws-medium") == (1, 4)
    monkeypatch.setattr(chain.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(chain, "physical_gb", lambda: 8.0)
    assert chain.bounds_for("local") == (1, 8)  # half the machine's memory: 4 GB, 8 workers
    monkeypatch.setattr(chain, "physical_gb", lambda: 4.0)
    assert chain.bounds_for("local") == (1, 4)
    try:
        chain.bounds_for("aws-huge")
    except SystemExit as unknown:
        assert "aws-huge" in str(unknown)
    else:
        raise AssertionError("an unknown capacity must be refused")


def test_a_started_subpipeline_is_held_to_the_profiles_range(monkeypatch, tmp_path):
    subpipelines = [_subpipeline("a1", minutes=600)]
    subpipelines[0]["workers"] = 8  # the load jobs file asks for eight; a small task carries two
    state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=10)
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    _run_auto(subpipelines, state, slots=2, deadline=now["t"] + chain.timedelta(minutes=20), bounds=(1, 2))
    assert started[0] == ("a1", 2)


def test_a_started_subpipeline_is_told_the_capacity_it_runs_on_so_its_own_check_uses_the_same_range(monkeypatch, tmp_path):
    commands = []
    subpipelines = [_subpipeline("a1", minutes=600)]
    state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=10)
    original = chain.subprocess.Popen
    monkeypatch.setattr(chain.subprocess, "Popen", lambda command, **kw: commands.append(command) or original(command, **kw))
    monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: "ok")
    _run_auto(subpipelines, state, slots=2, deadline=now["t"] + chain.timedelta(minutes=20), bounds=(1, 4), capacity="aws-medium")
    assert commands[0][commands[0].index("--capacity") + 1] == "aws-medium"


def test_every_run_mode_holds_a_subpipelines_workers_to_the_capacity_not_only_the_scheduler():
    subpipelines = [{"name": "gleif", "workers": 8}, {"name": "small", "workers": 2}, {"name": "tiny", "workers": 1}]
    assert [s["workers"] for s in chain.clamped(subpipelines, "local", capacity=(1, 4.0))] == [4, 2, 1]  # a medium task starts GLEIF at 4
    assert [s["workers"] for s in chain.clamped(subpipelines, "local", capacity=(2, 8.0))] == [8, 2, 1]  # and a larger one at 8
    assert subpipelines[0]["workers"] == 8  # the load jobs file's own subpipelines are not changed


def test_a_state_file_from_another_store_is_set_aside_so_its_done_lines_never_satisfy_a_wait(tmp_path):
    state = tmp_path / "chain.log"
    state.write_text("11-15 14:21:31 ET chain store aaaa1111\n11-15 14:21:31 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222") == "set aside"  # a different store: the old lines are archived
    assert chain.done_subpipelines(state) == set()
    assert state.read_text().endswith("chain store bbbb2222 generation ?\n")
    assert (tmp_path / "chain.log.aaaa1111").read_text().count("company done") == 1
    state.write_text(state.read_text() + "11-18 06:40:00 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222") == "same"  # the same store: nothing is touched
    assert chain.done_subpipelines(state) == {"company"}
    fresh = tmp_path / "new.log"
    assert chain.ensure_store(fresh, "bbbb2222") == "fresh" and fresh.read_text().endswith("chain store bbbb2222 generation ?\n")


def test_a_state_file_with_lines_and_no_marker_is_set_aside_and_kept_never_trusted_and_never_a_reason_to_stop(tmp_path):
    """An old run's file under the same label (a hand-chosen name can repeat) must not stop a load or satisfy its waits."""
    state = tmp_path / "chain.log"
    state.write_text("11-15 14:21:31 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222") == "set aside"  # no marker: its done lines are not this store's to trust
    assert chain.done_subpipelines(state) == set() and state.read_text().endswith("chain store bbbb2222 generation ?\n")
    kept = [p for p in tmp_path.glob("chain.log.*") if p.suffix != ".lock"]
    assert [p.name for p in kept] == ["chain.log.unmarked"] and kept[0].read_text() == "11-15 14:21:31 ET company done: Done\n"  # kept
    state.write_text("11-15 14:21:31 ET company done: Done\n")  # a second old file under the same label: nothing is overwritten
    assert chain.ensure_store(state, "bbbb2222") == "set aside"
    assert sorted(p.name for p in tmp_path.glob("chain.log.*") if p.suffix != ".lock") == ["chain.log.unmarked", "chain.log.unmarked.2"]
    adopted = tmp_path / "adopt.log"
    adopted.write_text("11-15 14:21:31 ET company done: Done\n")
    assert chain.ensure_store(adopted, "bbbb2222", adopt=True) == "adopted"  # the operator's word keeps it, as before
    assert chain.done_subpipelines(adopted) == {"company"} and chain.ensure_store(adopted, "bbbb2222") == "same"


def test_a_reset_store_at_the_same_address_is_another_store_so_a_reused_label_skips_nothing(tmp_path):
    """The address names the instance, and a reset keeps it: the database's creation identity says the data went."""
    state = tmp_path / "chain.log"
    assert chain.ensure_store(state, "bbbb2222", generation="1001") == "fresh"
    assert state.read_text().endswith("chain store bbbb2222 generation 1001\n")
    state.write_text(state.read_text() + "11-18 06:40:00 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222", generation="1001") == "same"
    assert chain.ensure_store(state, "bbbb2222", generation="") == "same"  # unreadable now: never archive a running load's file
    assert chain.done_subpipelines(state) == {"company"}
    assert chain.ensure_store(state, "bbbb2222", generation="2002") == "set aside"  # the databases were made again
    assert chain.done_subpipelines(state) == set()
    assert state.read_text().endswith("chain store bbbb2222 generation 2002\n")
    assert (tmp_path / "chain.log.bbbb2222-1001").read_text().count("company done") == 1
    older = tmp_path / "older.log"
    older.write_text("11-15 14:21:31 ET chain store bbbb2222\n11-15 14:21:31 ET company done: Done\n")  # a marker with no generation
    assert chain.ensure_store(older, "bbbb2222", generation="3003") == "set aside"  # it cannot show the store was not made again


def test_the_database_generation_is_unreadable_as_an_empty_string_never_an_error_or_an_address(monkeypatch):
    import psycopg2

    def refuse(*args, **kwargs):
        raise psycopg2.OperationalError("could not connect to server at an-address")

    monkeypatch.setattr(psycopg2, "connect", refuse)
    assert chain.database_generation("postgresql+psycopg2://u:p@h.invalid:5432/mdm") == ""


def test_two_lanes_starting_at_once_against_another_stores_file_set_it_aside_once_and_lose_nothing(tmp_path):
    import threading

    state = tmp_path / "chain.log"
    state.write_text("11-15 14:21:31 ET chain store aaaa1111\n11-15 14:21:31 ET company done: Done\n")
    results, start = [], threading.Barrier(2)

    def lane():
        start.wait()
        results.append(chain.ensure_store(state, "bbbb2222"))

    threads = [threading.Thread(target=lane) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["same", "set aside"]
    assert (tmp_path / "chain.log.aaaa1111").read_text().count("company done") == 1  # the archive kept its lines
    assert state.read_text().count("chain store bbbb2222") == 1


def test_a_store_is_named_by_its_address_without_ever_showing_it():
    one = chain.store_id("postgresql://a:secret@host-one.invalid:5432/mdm")
    assert one == chain.store_id("postgresql+psycopg2://b:other@HOST-ONE.invalid:5432/silver")  # any login, database or case
    assert one == chain.store_id("postgresql://a:secret@host-one.invalid/mdm")  # the default port is 5432
    assert one != chain.store_id("postgresql://a:secret@host-two.invalid:5432/mdm")
    assert len(one) == 8 and "host-one" not in one and "secret" not in one
    assert chain.store_id("postgresql://u:pa/ss@host-one.invalid:5432/mdm") == one  # an unescaped slash in a password


def test_a_url_that_names_no_host_is_an_error_not_a_shared_name_and_a_socket_names_its_directory():
    import pytest

    for url in ("", "postgresql:///mdm", "not a url"):
        with pytest.raises(ValueError, match="names no host"):
            chain.store_id(url)
    assert chain.store_id("postgresql:///mdm?host=/var/run/pg-a") != chain.store_id("postgresql:///mdm?host=/var/run/pg-b")


def test_a_retry_is_pointless_only_when_the_same_error_comes_back_with_nothing_moved_and_not_a_lock_or_the_window():
    error = "ValueError: Subpipeline sec_tickers: no document of the bundle matches '*company_tickers_exchange*'"
    assert chain.retry_is_pointless(error, error)
    assert chain.retry_is_pointless("Blocked: silver.t: refused (SQLSTATE 42501)", "Blocked: silver.t: refused (SQLSTATE 42501)")
    assert not chain.retry_is_pointless("", error)  # a first failure is retried, unless it names a cause that never clears
    stopped = "Load stopped: 146 of 150 did not finish: bundle 1: rules run --source failed with status 1"
    refused = "Traceback ...\nValueError: Source native revision has contradictory publications: a record of this revision"
    assert chain.retry_is_pointless("", stopped, refused)  # the same inputs give the same refusal: a retry only adds runs
    assert not chain.retry_is_pointless("", stopped, "OperationalError: server closed the connection unexpectedly")
    kept = "$ rules run\nTraceback\n  File x\n" + "ValueError: Source native revision has contradictory publications\n" * 3
    assert chain.cause_of(kept) == "3 times: ValueError: Source native revision has contradictory publications"
    assert chain.cause_of("nothing raised here") == ""
    assert not chain.retry_is_pointless(error, "ValueError: another failure")
    late = "Load stopped: 2 of 149 did not finish: bundle 42 did not finish before the deadline"
    assert not chain.retry_is_pointless(late, late)  # the window ran out; the next attempt resumes where it stopped
    moved = ("Load stopped: 1 of 149 did not finish: bundle 17: DeadlockDetected",
             "Load stopped: 1 of 149 did not finish: bundle 230: DeadlockDetected")
    assert not chain.retry_is_pointless(*moved)  # the bundle moved: it is making progress
    for locked in ("DeadlockDetected: deadlock detected", "LockNotAvailable: canceling statement due to lock timeout",
                   "OperationalError: could not connect to server", "connection timed out"):
        assert not chain.retry_is_pointless(locked, locked), locked  # these clear when the other load ends


def test_a_subpipeline_whose_capture_has_no_readable_receipts_stops_at_its_first_attempt():
    stopped = "Load stopped: 0 of 0 did not finish"
    for unreadable in ("FileNotFoundError: [Errno 2] No such file or directory: '/captures/c1/receipts.jsonl'",
                       "ValueError: receipts.jsonl exceeds 67108864 bytes"):
        assert chain.retry_is_pointless("", stopped, unreadable), unreadable


def test_the_errors_an_attempt_wrote_to_the_shared_error_log_are_kept_with_that_subpipeline_and_not_another_lanes(tmp_path):
    log = tmp_path / "load-errors.log"
    log.write_text("$ old command\nOldError: before this attempt\n")
    offset = (log.stat().st_ino, log.stat().st_size)
    log.write_text(log.read_text()
                   + "$ rules run --source sec.x --target mastering --work-run-id r\nValueError: postgresql://u:pw@h:5432/db failed\n"
                   + "$ mdm prepare-capture --source openfigi --target mastering --capture /c\nKeyError: another lane's block\n")
    kept = chain.errors_since(log, offset, "sec.x", "mastering")
    assert "ValueError" in kept and "OldError" not in kept and "another lane" not in kept
    assert "pw" not in kept and "<addr>" in kept
    assert "another lane" in chain.errors_since(log, offset)  # with no subpipeline named, every block since the offset
    assert chain.errors_since(tmp_path / "missing.log", (0, 0), "sec.x", "mastering") == ""


def test_ipo_has_a_window_that_fits_its_bundles_and_runs_several_at_once():
    ipo = BY_NAME["ipo"]
    assert ipo["minutes"] * ipo["attempts"] >= 300  # 149 bundles at about two minutes each, one at a time
    assert ipo["bundles"] >= 4  # measured: one at a time took 181 minutes with the machine idle


def test_redaction_hides_every_address_form_and_every_value_named_like_a_secret():
    text = ("ValueError: postgresql+psycopg2://u:pw1@h.invalid:5432/mdm and postgres://v:pw2@h2.invalid/x and https://a:b@c.invalid/p; "
            "host=h.invalid password=pw3 dsn=postgresql://w:pw4@h3.invalid/y token: abc123 api_key='k-5' SECRET=s6 url=http://z.invalid")
    hidden = chain.redact(text)
    for leaked in ("pw1", "pw2", "pw3", "pw4", "abc123", "k-5", "s6", "h.invalid", "h2.invalid", "h3.invalid", "z.invalid", "u:", "b@c"):
        assert leaked not in hidden, (leaked, hidden)
    assert "ValueError" in hidden and "<addr>" in hidden and "<hidden>" in hidden


def test_redaction_hides_a_server_a_driver_names_in_words_and_every_name_holding_a_secret_word_but_keeps_an_exceptions_name():
    text = ('connection to server at "db.invalid" (10.1.2.3), port 5432 failed; could not translate host name "other.invalid" to address; '
            "account abc-xy1.snowflakecomputing.com refused; MDM_DB_URL=v1 publication_key: v2 {\"access_token\": \"v3\"} "
            "KeyError: 'letters' URLError: timed out {'host': 'inner.invalid', \"hostname\": \"third.invalid\"} hostaddr=10.9.8.7")
    hidden = chain.redact(text)
    for leaked in ("db.invalid", "10.1.2.3", "other.invalid", "snowflakecomputing.com", "v1", "v2", "v3", "inner.invalid",
                   "third.invalid", "10.9.8.7"):
        assert leaked not in hidden, (leaked, hidden)
    assert "port 5432 failed" in hidden and "KeyError: 'letters'" in hidden and "URLError: timed out" in hidden


PS = """  100     1 0:10.00  50000 uv run --no-sync edgar-warehouse load --source gleif --target mastering --capture /c
  101   100 14:00.00 80000 /x/python /x/edgar_warehouse/driver.py
  102   101 3:00.00  90000 /x/python -c from edgar_warehouse.cli import main; ... rules run --source gleif --target mastering
  103   102 15:50.00 40000 /x/python -c from multiprocessing.spawn import spawn_main; spawn_main(tracker_fd=5)
  104   102 15:40.00 41000 /x/python -c from multiprocessing.spawn import spawn_main; spawn_main(tracker_fd=5)
  200     1 9:00.00  60000 /x/python -c from edgar_warehouse.cli import main; ... rules run --source other --target silver
  201   200 5:00.00  60000 /x/python -c from multiprocessing.spawn import spawn_main; spawn_main(tracker_fd=5)
"""


def test_a_loads_processes_include_the_workers_it_started_whose_command_lines_name_no_source():
    pids = chain.load_pids(PS, "gleif", "mastering")
    assert sorted(pids) == [100, 101, 102, 103, 104]  # the two spawned workers count; the other load's do not
    assert chain.load_pids(PS, "other", "silver") == {200: 540.0, 201: 300.0}
    assert chain.load_pids("", "gleif", "mastering") == {}


def test_a_workers_range_can_use_a_subpipelines_measured_memory_not_only_the_default_share():
    assert chain.workers_range(vcpu=8, memory_gb=4) == (1, 8)  # the default half gigabyte a worker: eight
    assert chain.workers_range(vcpu=8, memory_gb=4, worker_gb=0.1) == (1, 32)  # measured at 100 MB: four to a vCPU, 32
    subpipelines = [{"name": "gleif", "workers": 16, "worker_gb": 0.1}, {"name": "plain", "workers": 16}]
    held = chain.clamped(subpipelines, "local", capacity=(8, 4.0))
    assert [s["workers"] for s in held] == [16, 8]  # GLEIF keeps its 16; a subpipeline with no measure is held to eight
    assert [s["workers"] for s in chain.clamped(subpipelines, "local", capacity=(1, 2.0))] == [4, 4]  # a 1 vCPU, 2 GB machine


def test_the_status_header_says_writes_are_counted_at_commit(tmp_path, monkeypatch):
    monkeypatch.setattr(chain, "external_loads", lambda: set())
    header = chain.status([], tmp_path / "state.log", None, sample=0)[0]
    assert "counted when a transaction commits" in header and "0 running" in header


def test_the_workers_a_load_runs_with_are_read_from_its_command_line_not_the_chain_file():
    assert chain.load_workers(PS.replace("--capture /c", "--capture /c --workers 8"), "gleif", "mastering") == 8
    assert chain.load_workers(PS, "gleif", "mastering") is None  # no --workers flag on that line
    assert chain.load_workers(PS, "none", "mastering") is None


def test_the_skills_that_operate_and_recover_loads_point_to_the_one_root_cause_method():
    method = ROOT / "skills/data-platform/ROOT-CAUSE.md"
    assert method.exists()
    text = method.read_text()
    for needed in ("Doubt the instrument first", "answer each why from evidence", "Four lines in business words", "never the chain"):
        assert needed.lower() in text.lower(), needed
    for skill in ("data-platform", "data-operations", "bookkeeping", "data-onboarding", "refining-rules", "data-profiling",
                  "data-quality", "change-journal"):
        assert "ROOT-CAUSE.md" in (ROOT / f"skills/{skill}/SKILL.md").read_text(), skill  # linked, never copied


def test_a_cpu_time_with_days_is_read_and_one_unreadable_row_never_breaks_the_listing():
    assert chain.cpu_seconds("1-02:03:04") == 86400 + 2 * 3600 + 3 * 60 + 4
    listing = "  1     0 1-02:03:04 100 /usr/sbin/other\n  100   1 0:10.00 50000 uv run edgar-warehouse load --source gleif --target mastering\n  101   100 not-a-time 1 worker\n"
    assert chain.load_pids(listing, "gleif", "mastering") == {100: 10.0, 101: 0.0}  # a bad time is zero, never an exception


def test_a_listing_row_with_no_arguments_still_reaches_its_workers():
    listing = "  100     1 0:10.00  50000\n  101   100 5:00.00  9000 /x/python -c from multiprocessing.spawn import spawn_main\n"
    assert chain.load_pids(listing, "gleif", "mastering") == {}  # nothing names the load: no match, and no crash
    listing += "  102     1 0:01.00  50000 uv run edgar-warehouse load --source gleif --target mastering\n  103   102 7:00.00 9000\n"
    assert sorted(chain.load_pids(listing, "gleif", "mastering")) == [102, 103]  # a blank-args child of the driver is its worker


def test_a_worker_memory_that_is_not_a_positive_finite_number_is_refused_and_the_division_is_exact(tmp_path):
    import pytest

    assert chain.workers_range(vcpu=8, memory_gb=4.0, worker_gb=0.4) == (1, 10)  # 4.0 // 0.4 is 9.0 in floating point
    for bad in (0, -1, float("inf"), float("nan"), 1e9):
        path = tmp_path / "chain.yaml"
        path.write_text(yaml.safe_dump({"defaults": {"workers": 2, "bundles": 1}, "capture_label": "l", "subpipelines": [
            {"name": "x", "minutes": 60, "worker_gb": bad}]}))
        # an infinite or not-a-number value is refused by the rules reader itself, before the subpipeline's check
        with pytest.raises(ValueError, match="worker_gb|ambiguous"):
            chain.load_jobs(path)


SUBPIPELINE_LOG = """Bundle 1/2: 512 of 512 documents to load
  run 11111111-1111-4111-8111-111111111111 complete in 1.6 min
Bundle 2/2: 512 of 512 documents to load
  run 22222222-2222-4222-8222-222222222222 complete in 1.4 min
Done: 1024 documents loaded, 0 already loaded before
"""


def test_the_run_to_publish_is_the_last_one_a_subpipeline_completed():
    assert chain.last_run_id(SUBPIPELINE_LOG) == "22222222-2222-4222-8222-222222222222"
    assert chain.last_run_id("Done: 1 documents loaded\n") is None  # a subpipeline that finished with no run of its own publishes nothing
    assert chain.last_run_id("") is None


def test_only_the_catalogs_address_and_token_reach_the_status_command_and_only_when_both_are_set(tmp_path):
    env = tmp_path / ".env"
    env.write_text("export OPENMETADATA_URL=http://127.0.0.1:8587/api\nOPENMETADATA_TOKEN='t-invented'\n"
                   "OPENMETADATA_ADMIN_PASSWORD=never-passed\nSOMETHING_ELSE=x\n")
    assert chain.catalog_env(env) == {"OPENMETADATA_URL": "http://127.0.0.1:8587/api", "OPENMETADATA_TOKEN": "t-invented"}
    env.write_text("OPENMETADATA_URL=http://127.0.0.1:8587/api\n")
    assert chain.catalog_env(env) == {}  # no token: nothing is published, and nothing is partly set
    assert chain.catalog_env(tmp_path / "missing.env") == {}


def test_the_catalogs_answer_is_read_as_published_or_not_with_its_cause_and_never_raises():
    confirmed = '{"ok": true, "status": "confirmed", "pipeline_status": {"execution_status": "Successful", "failed_tasks": 0}}'
    assert chain.catalog_outcome(confirmed) == "confirmed as Successful"
    assert chain.catalog_outcome(confirmed.replace("Successful", "Pending")) == "confirmed as Pending"
    assert chain.catalog_outcome('{"cause": "OpenMetadata endpoint did not answer", "ok": false, "status": "failed"}') == \
        "not published: OpenMetadata endpoint did not answer"
    assert chain.catalog_outcome("not json at all") == "not published: no readable answer"
    assert chain.catalog_outcome("") == "not published: no readable answer"
    assert chain.catalog_outcome(confirmed + "\n}") == "confirmed as Successful"  # a stray brace after the answer


def test_a_finished_subpipeline_never_calls_the_catalog_and_a_catch_up_is_its_own_command():
    """The catalog describes a load and takes no part in it: the subpipeline loop names no catalog, and `--catalog-status` publishes later."""
    import inspect
    assert "catalog" not in inspect.getsource(chain.run_attempts).lower() and not hasattr(chain, "after_done")
    assert "--catalog-status" in inspect.getsource(chain.main)


def test_a_catch_up_publishes_the_status_of_every_subpipeline_already_done_from_its_own_log(monkeypatch, tmp_path):
    state = tmp_path / "chain.log"
    state.write_text("11-18 06:40:00 ET a1 done: Done\n11-18 06:50:00 ET b1 done: Done\n")
    (tmp_path / "chain-fresh-v1-a1.log").write_text(SUBPIPELINE_LOG)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    monkeypatch.setattr(chain, "note", lambda message, path: None)
    seen = []
    monkeypatch.setattr(chain, "publish_catalog_status", lambda subpipeline: seen.append(subpipeline["name"]) or "published to svc.t")
    monkeypatch.setattr(chain, "publish_catalog_quality", lambda subpipeline: "quality results confirmed")
    subpipelines = [_subpipeline("a1"), _subpipeline("b1"), _subpipeline("c1")]
    assert chain.catch_up(subpipelines, state) == {"a1": "published to svc.t", "b1": "published to svc.t", "c1": None}
    assert seen == ["a1", "b1"]  # c1 is not done: nothing to say


def test_a_subpipeline_publishes_its_quality_results_from_its_run_and_its_status_even_when_the_quality_publish_fails(monkeypatch, tmp_path):
    state, notes, commands = tmp_path / "chain.log", [], []
    (tmp_path / "chain-fresh-v1-a1.log").write_text(SUBPIPELINE_LOG)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    monkeypatch.setattr(chain, "note", lambda message, path: notes.append(message))
    monkeypatch.setattr(chain, "catalog_env_file", lambda *args: tmp_path / "catalog.env")
    (tmp_path / "catalog.env").write_text("OPENMETADATA_URL=http://127.0.0.1:8587/api\nOPENMETADATA_TOKEN=t\n")
    monkeypatch.setattr(chain, "worker_env", lambda: {})

    def fake(command, env, timeout=60):
        commands.append(command[command.index("rules"):command.index("--root")])
        if "publish" in command:
            return "", "boom"
        return '{"ok": true, "pipeline_status": {"execution_status": "Successful"}}', ""

    monkeypatch.setattr(chain, "run_catalog_status", fake)
    assert chain.tell_catalog(_subpipeline("a1"), state) == "confirmed as Successful"
    run = "22222222-2222-4222-8222-222222222222"
    assert commands == [["rules", "catalog", "publish", "--bookkeeping-run", run], ["rules", "catalog", "status", "--bookkeeping-run", run]]
    assert notes[0].startswith("a1 catalog quality: not published") and notes[1] == "a1 catalog status: confirmed as Successful"


def test_the_status_command_gets_a_short_environment_the_bookkeeping_login_and_the_catalog_and_nothing_else():
    base = {"PATH": "/bin", "HOME": "/h", "AWS_SECRET_ACCESS_KEY": "no", "SOME_DATABASE_URL": "no", "OPENMETADATA_ADMIN_PASSWORD": "no"}
    worker = {"DATA_URL": "postgresql://b:p@h/data", "CONTROL_URL": "postgresql://b:p@h/control", "BOOKKEEPING_MANIFEST_ROOT": "file:///x",
              "OTHER_SECRET": "no"}
    catalog = {"OPENMETADATA_URL": "http://127.0.0.1:8587/api", "OPENMETADATA_TOKEN": "t"}
    given = chain.status_env(base, worker, catalog)
    assert set(given) == {"PATH", "HOME", "DATA_URL", "CONTROL_URL", "OPENMETADATA_URL", "OPENMETADATA_TOKEN"}
    assert "no" not in given.values()  # no other login, key or password reaches it


def test_the_status_command_gets_the_address_map_of_a_run_whose_documents_are_kept_elsewhere():
    base = {"PATH": "/bin", "BOOKKEEPING_ARTIFACT_MAP": "file:///data/manifests=s3://invented/load/manifests", "AWS_SECRET_ACCESS_KEY": "no"}
    given = chain.status_env(base, {}, {})
    assert given["BOOKKEEPING_ARTIFACT_MAP"].endswith("=s3://invented/load/manifests") and "AWS_SECRET_ACCESS_KEY" not in given


def test_a_subpipeline_that_loaded_nothing_new_in_its_last_attempt_publishes_the_run_of_an_earlier_one(tmp_path, monkeypatch):
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    (tmp_path / "chain-fresh-v1-a1.log").write_text("Bundle 1/1: all 5 documents already loaded\nDone: 0 documents loaded, 5 already loaded before\n")
    (tmp_path / "chain-fresh-v1-a1.log.attempt-1").write_text(SUBPIPELINE_LOG.replace("22222222", "33333333"))
    (tmp_path / "chain-fresh-v1-a1.log.attempt-2").write_text(SUBPIPELINE_LOG)
    assert chain.subpipeline_run_id("a1") == "22222222-2222-4222-8222-222222222222"  # its newest attempt that ran one
    assert chain.subpipeline_run_id("none") is None
    (tmp_path / "chain-fresh-v1-a1.log.attempt-1.errors").write_text("a failed attempt's captured errors")  # not an attempt's log
    assert chain.subpipeline_run_id("a1") == "22222222-2222-4222-8222-222222222222"


def test_a_subpipeline_whose_last_process_loaded_nothing_publishes_the_run_its_moved_process_completed(tmp_path, monkeypatch):
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    (tmp_path / "chain-fresh-v1-a1.log").write_text("Bundle 1/1: all 5 documents already loaded\nDone: 0 documents loaded, 5 already loaded before\n")
    (tmp_path / "chain-fresh-v1-a1.log.attempt-1").write_text(SUBPIPELINE_LOG.replace("22222222", "33333333"))
    (tmp_path / "chain-fresh-v1-a1.log.attempt-2.move-1").write_text(SUBPIPELINE_LOG.replace("22222222", "44444444"))
    (tmp_path / "chain-fresh-v1-a1.log.attempt-2.move-2").write_text(SUBPIPELINE_LOG)
    assert chain.subpipeline_run_id("a1") == "22222222-2222-4222-8222-222222222222"  # the newest moved process of the newest attempt
    (tmp_path / "chain-fresh-v1-a1.log.attempt-2").write_text(SUBPIPELINE_LOG.replace("22222222", "55555555"))
    assert chain.subpipeline_run_id("a1") == "22222222-2222-4222-8222-222222222222".replace("22222222", "55555555")  # an attempt's own log ran after its moves


def test_a_bad_line_in_the_env_file_never_hides_the_catalog_pair(tmp_path):
    env = tmp_path / ".env"
    env.write_text("STUB_NOTE=it's\nOPENMETADATA_URL=http://127.0.0.1:8587/api\nOPENMETADATA_TOKEN='t-invented'\n")
    assert chain.catalog_env(env) == {"OPENMETADATA_URL": "http://127.0.0.1:8587/api", "OPENMETADATA_TOKEN": "t-invented"}


def test_a_catalog_that_hangs_is_cut_off_at_sixty_seconds_with_its_whole_process_group(monkeypatch):
    killed = []

    class Hung:
        pid = 4242

        def communicate(self, timeout=None):
            if timeout == 60:
                raise chain.subprocess.TimeoutExpired("x", 60)
            return ("", "")

    monkeypatch.setattr(chain.subprocess, "Popen", lambda *a, **k: Hung())
    monkeypatch.setattr(chain.os, "killpg", lambda pid, sig: killed.append(pid))
    assert chain.run_catalog_status(["x"], {})[0] == ""
    assert killed == [4242]  # the group, so no orphan keeps calling the catalog


def test_the_catalogs_private_file_is_found_by_the_variable_then_the_private_folder_then_the_checkout(tmp_path):
    home, root = tmp_path / "home", tmp_path / "repo"
    (home / ".config/edgartools").mkdir(parents=True)
    root.mkdir()
    (root / ".env").write_text("x=1\n")
    assert chain.catalog_env_file({}, home, root) == root / ".env"  # the legacy place
    private = home / ".config/edgartools/openmetadata.env"
    private.write_text("x=1\n")
    assert chain.catalog_env_file({}, home, root) == private  # the private folder outside any checkout comes first
    named = tmp_path / "elsewhere.env"
    named.write_text("x=1\n")
    assert chain.catalog_env_file({"OPENMETADATA_ENV_FILE": str(named)}, home, root) == named  # the operator's variable wins
    assert chain.catalog_env_file({"OPENMETADATA_ENV_FILE": str(tmp_path / "gone.env")}, home, root) == private  # a missing one is skipped


RUNS = [
    {"run_id": "r-old", "name": "sec.nport.security", "target": "silver", "state": "complete", "completed_at": "2026-11-18 11:00:00+00:00"},
    {"run_id": "r-new", "name": "sec.nport.security", "target": "silver", "state": "complete", "completed_at": "2026-11-18 13:00:00+00:00"},
    {"run_id": "r-other", "name": "sec.nport.security", "target": "mastering", "state": "complete", "completed_at": "2026-11-18 14:00:00+00:00"},
    {"run_id": "r-live", "name": "sec.nport.security", "target": "silver", "state": "running", "completed_at": None},
]


def test_the_latest_completed_run_of_a_source_and_target_comes_from_bookkeepings_own_rows():
    assert chain.latest_run(RUNS, "sec.nport.security", "silver") == "r-new"  # not the older one, not another target's, not a live one
    assert chain.latest_run(RUNS, "sec.nport.security", "mastering") == "r-other"
    assert chain.latest_run(RUNS, "gleif", "mastering") is None
    assert chain.latest_run([], "x", "y") is None


def test_a_subpipeline_with_no_run_in_any_log_falls_back_to_bookkeepings_latest_for_its_source_and_target(monkeypatch, tmp_path):
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    (tmp_path / "chain-fresh-v1-s1.log").write_text("Bundle 1/1: all 1 documents already loaded\n")
    monkeypatch.setattr(chain, "bookkeeping_runs", lambda: RUNS)
    subpipeline = {"name": "s1", "source": "sec.nport.security", "target": "silver"}
    assert chain.run_to_publish(subpipeline) == "r-new"
    (tmp_path / "chain-fresh-v1-s1.log").write_text(SUBPIPELINE_LOG)
    assert chain.run_to_publish(subpipeline) == "22222222-2222-4222-8222-222222222222"  # the log, when it names one, wins


def test_the_engine_is_the_executable_the_operator_names_else_uv(monkeypatch):
    assert chain.engine_command({"EDGAR_WAREHOUSE": "/x/venv/bin/edgar-warehouse"}) == ["/x/venv/bin/edgar-warehouse"]
    assert chain.engine_command({}) == ["uv", "run", "--no-sync", "edgar-warehouse"]


def test_an_answer_that_cannot_be_read_names_why_from_the_commands_last_error_line():
    assert chain.catalog_outcome("", "warning: x\nerror: Failed to spawn: edgar-warehouse\n  cause: No such file or directory") == \
        "not published: no readable answer (cause: No such file or directory)"
    assert chain.catalog_outcome("", "") == "not published: no readable answer"
    assert "postgresql://" not in chain.catalog_outcome("", "boom postgresql://u:pw@h/db")  # an address is hidden


def test_bookkeepings_runs_are_asked_for_within_the_commands_own_maximum_and_a_full_page_is_said_to_be_possibly_cut(monkeypatch):
    seen = {}

    def fake(command, env, timeout=60):
        seen["limit"] = int(command[command.index("--limit") + 1])
        return '[{"run_id": "r1"}]', ""

    monkeypatch.setattr(chain, "run_catalog_status", fake)
    monkeypatch.setattr(chain, "_RUNS", None)
    assert chain.bookkeeping_runs() == [{"run_id": "r1"}]
    assert seen["limit"] == chain.RUNS_LIMIT == 1000  # `bookkeeping runs` refuses more than 1000
    assert chain.runs_may_be_cut([{}] * 1000) and not chain.runs_may_be_cut([{}] * 999)


def test_a_missing_worker_env_means_no_bookkeeping_login_not_a_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(chain, "STORES", tmp_path)  # a machine with no stores folder: CI, or a fresh checkout
    assert chain.worker_env() == {}
    (tmp_path / "worker.env").write_text("export DATA_URL='postgresql://b:p@h/data'\n")
    assert chain.worker_env() == {"DATA_URL": "postgresql://b:p@h/data"}
    monkeypatch.setattr(chain, "_RUNS", None)
    monkeypatch.setattr(chain, "run_catalog_status", lambda command, env, timeout=60: ("[]", ""))
    (tmp_path / "worker.env").unlink()
    assert chain.bookkeeping_runs() == []  # reads nothing, asks nothing it cannot, never raises


def test_the_finish_brings_the_lookups_up_to_date_before_the_links(monkeypatch):
    """Every finish builds them (the build reads only what changed since the last one), so a reader never meets an empty lookup."""
    calls = []
    monkeypatch.setattr(chain, "run", lambda args, env, log=None: calls.append(args) or 0)
    monkeypatch.setattr(chain, "note", lambda message, state: None)
    assert chain.finish({}, Path("/dev/null")) is True
    assert calls == [["mdm", "build-lookups"], ["silver", "derive"], ["silver", "links"]]


def test_the_lookups_flag_is_refused_because_the_finish_always_builds_them(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--lookups", "--finish"])
    with pytest.raises(SystemExit) as refused:
        chain.main()
    assert refused.value.code == 2 and "--lookups" in capsys.readouterr().err


def test_a_file_made_while_the_generation_was_unreadable_learns_it_later_so_a_reset_is_still_caught(tmp_path):
    state = tmp_path / "chain.log"
    assert chain.ensure_store(state, "bbbb2222", generation="") == "fresh"  # a blip at creation: the marker names no generation
    state.write_text(state.read_text() + "11-18 06:40:00 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222", generation="2002") == "same"  # the next start can read it: the file learns it
    assert state.read_text().splitlines()[-1].endswith("chain store bbbb2222 generation 2002")
    assert chain.done_subpipelines(state) == {"company"}
    assert chain.ensure_store(state, "bbbb2222", generation="3003") == "set aside"  # and a reset after that is caught
    assert chain.done_subpipelines(state) == set()


def test_the_verdict_on_a_state_file_is_the_same_pure_answer_status_and_the_run_give():
    marked = "11-18 06:00:00 ET chain store aaaa1111 generation 7\n11-18 06:40:00 ET company done: Done\n"
    assert chain.state_verdict(marked, "aaaa1111", "7") == "same"
    assert chain.state_verdict(marked, "aaaa1111", "") == "same"  # unreadable: nothing is compared
    assert chain.state_verdict(marked, "aaaa1111", "8") == "set aside"  # databases made again
    assert chain.state_verdict(marked, "bbbb2222", "7") == "set aside"  # another store
    assert chain.state_verdict("11-18 06:40:00 ET company done: Done\n", "aaaa1111", "7") == "set aside"  # no marker
    assert chain.state_verdict("11-18 06:40:00 ET company done: Done\n", "aaaa1111", "7", adopt=True) == "adopted"
    assert chain.state_verdict("", "aaaa1111", "7") == "fresh"


def test_a_duty_files_data_database_names_the_store_and_a_file_without_one_names_none():
    assert chain.data_url({"DATA_URL": "postgresql+psycopg2://ops:pw@host.invalid:5432/data"}) == "postgresql://ops:pw@host.invalid:5432/data"
    assert chain.data_url({"CONTROL_URL": "postgresql://ops:pw@host.invalid:5432/control"}) is None


def test_full_swap_with_memory_to_spare_is_not_pressure_and_a_short_memory_is():
    """Swap used is a stock: macOS keeps it long after the pages that filled it are gone, so it cannot say the machine is pressed
    now. A scheduler that read it alone started nothing for a load it had just restarted (swap 85%, memory 56% free)."""
    assert chain.pressure(load=2.0, cores=8, swap_used=0.85, memory_free=0.56) == "low"  # room, so the workers may rise
    assert chain.pressure(load=2.0, cores=8, swap_used=0.85, memory_free=0.20) == "high"  # swap and little memory
    assert chain.pressure(load=2.0, cores=8, swap_used=0.10, memory_free=0.05) == "high"  # almost no memory, whatever the swap
    assert chain.pressure(load=2.0, cores=8, swap_used=0.85, memory_free=None) == "high"  # memory unreadable: the swap rule stands
    assert chain.memory_free_fraction("System-wide memory free percentage: 56%\n") == 0.56
    assert chain.memory_free_fraction("nothing here") is None


def test_the_memory_edges_of_pressure():
    assert chain.pressure(2.0, 8, 0.85, memory_free=0.25) == "ok"  # a quarter free: swap no longer presses, but there is no room to grow
    assert chain.pressure(2.0, 8, 0.85, memory_free=0.24) == "high"
    assert chain.pressure(2.0, 8, 0.10, memory_free=0.10) == "low"  # a tenth free is not yet short enough to press alone
    assert chain.pressure(2.0, 8, 0.10, memory_free=0.09) == "high"
    assert chain.pressure(2.0, 8, 0.60, memory_free=0.40) == "low"  # four tenths free is room whatever the swap
    assert chain.pressure(2.0, 8, 0.60, memory_free=0.39) == "ok"
    assert chain.pressure(2.0, 8, 0.76, memory_free=None) == "high"  # unreadable memory counts as short
    assert chain.pressure(13.0, 8, 0.95, relaxed=True, memory_free=0.5) == "ok"  # behind: the relaxed load limit still holds


def test_a_higher_priority_subpipeline_starts_before_one_with_a_longer_chain_behind_it():
    subpipelines = [_subpipeline("long", minutes=500), _subpipeline("tail", minutes=500), _subpipeline("urgent", minutes=5)]
    subpipelines[2]["priority"] = 1
    assert chain.ready(subpipelines, done=set(), running=set(), failed=set(), free=1) == ["urgent"]  # priority first, the chain second
    subpipelines[2]["priority"] = 3
    assert chain.ready(subpipelines, done=set(), running=set(), failed=set(), free=1) == ["long"]  # equal priority: the longest chain


def test_every_subpipeline_has_a_priority_of_one_two_or_three_and_the_chain_file_refuses_any_other(tmp_path):
    assert {subpipeline["priority"] for subpipeline in SUBPIPELINES} <= {1, 2, 3}
    shutil.copy(ROOT / "rules" / "load-jobs.yaml", tmp_path / "load-jobs.yaml")
    part = tmp_path / "load-jobs.finance.yaml"
    body = files.load(ROOT / "rules" / "load-jobs.finance.yaml")
    for bad in (4, True, 2.0):
        other = tmp_path / "load-jobs.yaml"
        body["subpipelines"][0]["priority"] = bad
        part.write_text(files.dumps(body))
        with pytest.raises(ValueError, match="priority"):
            chain.load_jobs(other)


def test_a_subpipeline_that_says_no_priority_is_three_and_starts_after_a_priority_two():
    subpipelines = [_subpipeline("plain", minutes=500), _subpipeline("second", minutes=5)]
    subpipelines[1]["priority"] = 2
    assert "priority" not in subpipelines[0]
    assert chain.ready(subpipelines, done=set(), running=set(), failed=set(), free=1) == ["second"]


def test_no_subpipeline_waits_on_one_of_a_lower_priority_than_the_subpipeline_that_follows_it():
    """A subpipeline that holds a higher tier behind it is at least that urgent itself: the priorities come from the chain behind a subpipeline."""
    follows = chain.needs(SUBPIPELINES)
    for name, before in follows.items():
        for earlier in before:
            assert BY_NAME[earlier]["priority"] <= BY_NAME[name]["priority"], (earlier, name)


def test_the_runbook_names_exactly_the_subpipelines_the_chain_file_gives_priority_one_and_two():
    section = (ROOT / "docs/runbooks/edgar-intelligence/init.md").read_text().split("## Load priority", 1)[1].split("\n## ", 1)[0]
    listed = {}
    for line in section.splitlines():
        row = re.match(r"\|\s*([12])\s*\|(.*?)\|", line)
        if row:
            listed[int(row.group(1))] = set(re.findall(r"`([a-z0-9-]+)`", row.group(2)))
    assert listed == {tier: {s["name"] for s in SUBPIPELINES if s["priority"] == tier} for tier in (1, 2)}
    assert "Every other subpipeline is priority 3" in section


def test_a_marker_with_no_generation_is_from_before_generations_and_does_not_survive_a_reset():
    """A store made again inherited 59 done subpipelines from a file whose marker named no generation, and the run ended at once."""
    legacy = "11-18 06:00:00 ET chain store aaaa1111\n11-18 06:40:00 ET company done: Done\n"
    assert chain.state_verdict(legacy, "aaaa1111", "7") == "set aside"
    assert chain.state_verdict(legacy, "aaaa1111", "") == "same"  # nothing readable to compare: nothing is thrown away
    marked_unread = "11-18 06:00:00 ET chain store aaaa1111 generation ?\n11-18 06:40:00 ET company done: Done\n"
    assert chain.state_verdict(marked_unread, "aaaa1111", "7") == "same"  # a blip at creation still learns it


def test_a_file_set_aside_for_a_missing_generation_is_kept_and_its_done_subpipelines_count_for_nothing(tmp_path):
    state = tmp_path / "chain.log"
    state.write_text("11-18 06:00:00 ET chain store bbbb2222\n11-18 06:40:00 ET company done: Done\n")
    assert chain.ensure_store(state, "bbbb2222", generation="9") == "set aside"
    assert chain.done_subpipelines(state) == set()
    assert [p.name for p in tmp_path.glob("chain.log.*") if not p.name.endswith(".lock")] == ["chain.log.bbbb2222-"]


def test_a_subpipeline_with_one_bundle_or_none_named_yet_is_never_moved(monkeypatch, tmp_path):
    """Two single-document subpipelines were stopped and started again ten times as the machine's load moved, each time losing the whole
    attempt; they never finished."""
    one = "gleif mastering: 1 documents in 1 bundles\nBundle 1/1: 1 of 1 documents to load\n"
    for text in (one, ""):
        monkeypatch.setattr(chain, "subpipeline_log_text", lambda name, text=text: text)
        subpipelines = [_subpipeline("a1", minutes=600)]
        subpipelines[0]["workers"] = 2
        state, started, killed, now = _timed(monkeypatch, tmp_path, subpipelines, ticks=10)
        levels = iter(["ok", "low", "low", "low", "high", "high", "low", "low", "high", "ok"])
        monkeypatch.setattr(chain, "machine_pressure", lambda relaxed=False: next(levels, "ok"))
        _run_auto(subpipelines, state, slots=2, deadline=now["t"] + chain.timedelta(minutes=90))
        assert [workers for _, workers in started] == [2] and killed == []


def test_only_a_log_naming_more_than_one_bundle_can_be_moved():
    assert chain.movable(LOG)
    assert not chain.movable("gleif mastering: 1 documents in 1 bundles\nBundle 1/1: 1 of 1 documents to load\n")
    assert not chain.movable("")


def test_a_verdict_has_one_kind_the_words_follow():
    busy = dict(log_age=2.0, cpu=40.0, lock_waiters=0)
    assert chain.verdict_kind(**busy) == "progressing"
    assert chain.verdict_kind(**{**busy, "log_age": 30.0, "cpu": 0.0}) == "stalled"
    assert chain.verdict_kind(**{**busy, "lock_waiters": 3}) == "progressing"  # waiters elsewhere on the store are no evidence of its own
    assert chain.verdict_kind(**{**busy, "lock_waiters": 3}, evidence=LOCK_WAITING) == "locked"
    assert chain.verdict_kind(**{**busy, "lock_waiters": 2}, evidence=LOCK_WAITING) == "progressing"  # one or two waiters are normal


def test_a_snapshot_names_the_state_of_every_subpipeline_and_what_a_waiting_subpipeline_waits_for(tmp_path, monkeypatch):
    subpipelines = [{"name": "a1", "source": "s1", "target": "mastering", "minutes": 60, "attempts": 2, "workers": 1},
             {"name": "b1", "source": "s2", "target": "mastering", "minutes": 60, "attempts": 2, "workers": 1,
              "waits_for": ["a1"]},
             {"name": "c1", "source": "s3", "target": "mastering", "minutes": 60, "attempts": 2, "workers": 1}]
    state = tmp_path / "state.log"
    state.write_text("11-23 07:00:00 ET a1 attempt 1 start\n11-23 07:10:00 ET a1 done: 5 min\n"
                     "11-23 07:10:30 ET c1 taken by lane 2\n11-23 07:11:00 ET c1 attempt 2 start\n")
    monkeypatch.setattr(chain, "external_loads", lambda: {("s3", "mastering")})
    monkeypatch.setattr(chain, "process_use", lambda source, target: ({1: 1.0}, 120.0))
    monkeypatch.setattr(chain, "machine_reading", lambda: {"load": 1.0, "cores": 8, "memory_free": 0.2})
    monkeypatch.setattr(chain, "database_load", lambda url: {"lock_waiters": 0})
    monkeypatch.setattr(chain, "database_sessions", lambda url: {})
    monkeypatch.setattr(chain, "subpipeline_sessions", lambda url: {"c1": {"active": 1, "idle_in_transaction": 0, "changed_min": 0.1,
                                                                    "statement": "insert mdm.mastering_record", "wait": "IO:DataFileRead"}})
    monkeypatch.setattr(chain, "database_writes", lambda url: {"mdm": 0})
    monkeypatch.setattr(chain, "writes_per_minute", lambda before, after, sample: {"mdm": 900.0})
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain.time, "sleep", lambda s: None)
    snap = chain.status_snapshot(subpipelines, state, "postgresql://x/y", sample=1)
    assert {s["name"]: s["state"] for s in snap["steps"]} == {"a1": "done", "b1": "waiting", "c1": "progressing"}
    assert next(s for s in snap["steps"] if s["name"] == "b1")["waits_for"] == ["a1"]
    (row,) = snap["running"]
    assert (row["name"], row["attempt"], row["store"], row["rows_per_min"]) == ("c1", 2, "mdm", 900.0)
    assert (snap["done"], snap["total"], snap["machine"]["memory_free"]) == (1, 3, 0.2)
    assert "c1 (lane 2, attempt 2" in "\n".join(chain.status_lines(snap))  # the text is the snapshot written out


def test_a_snapshot_keeps_lane_ownership_and_completion_from_the_same_reading(tmp_path, monkeypatch):
    state = tmp_path / "state.log"
    state.write_text("12-04 17:33:00 ET load begins\n12-04 17:33:01 ET first taken by lane 1\n")
    checked(monkeypatch, chain, "external_loads", set)

    def next_assignment(seconds):
        with state.open("a") as stream:
            stream.write("12-04 17:33:02 ET first done: Done\n12-04 17:33:02 ET next taken by lane 1\n")

    monkeypatch.setattr(chain.time, "sleep", next_assignment)
    snapshot = chain.status_snapshot([_subpipeline("first"), _subpipeline("next")], state, None, sample=0)
    assert [(subpipeline["lane"], subpipeline["state"]) for subpipeline in snapshot["steps"]] == [("1", "waiting"), ("-", "waiting")]


def test_a_subpipeline_the_scheduler_gave_up_on_is_failed_until_it_starts_again(tmp_path):
    state = tmp_path / "state.log"
    state.write_text("11-23 07:00:00 ET a1 attempt 1 start\n11-23 07:01:00 ET a1 attempt 1 stopped rc=1: boom\n"
                     "11-23 07:02:00 ET a1 stopped: the same failure came back\n"
                     "11-23 07:03:00 ET b1 attempt 1 start\n11-23 07:04:00 ET b1 stopped: the same failure came back\n"
                     "11-23 07:05:00 ET b1 attempt 1 start\n")
    assert chain.failed_subpipelines(state) == {"a1"}  # an attempt's own stop is not the scheduler giving up; b1 started again


def test_status_uses_the_explicit_run_label(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "RUN", "fresh-v1")
    monkeypatch.setattr(chain, "external_loads", lambda: set())
    (tmp_path / "chain-after-clear.log").write_text("11-25 13:00:00 ET company done: loaded\n")
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--status", "--json", "--run", "after-clear"])

    assert chain.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["run"] == "after-clear"
    assert report["done"] == 1
    assert next(subpipeline for subpipeline in report["steps"] if subpipeline["name"] == "company")["state"] == "done"


def test_finish_records_how_long_it_took_against_its_bound(monkeypatch):
    notes = []
    monkeypatch.setattr(chain, "run", lambda args, env, log=None: 0)
    monkeypatch.setattr(chain, "note", lambda message, state: notes.append(message))
    chain.finish({}, Path("/dev/null"))
    assert any(m.startswith("finish took ") and "min" in m for m in notes) and notes[-1] == "chain done"


@pytest.mark.parametrize("failing", ["links", "build-lookups"])
def test_a_failed_finish_build_fails_the_finish_and_the_load_is_not_complete(failing, tmp_path, monkeypatch):
    """A build that exits non-zero leaves no `chain done`, and `--finish` exits non-zero, so the load's execution fails."""
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "RUN", "finish-fails")
    monkeypatch.setattr(chain, "run", lambda args, env, log=None: 1 if failing in args else 0)
    state = tmp_path / "chain-finish-fails.log"
    state.write_text("11-26 05:00:00 ET load begins\n")

    def note(message, path):
        with path.open("a") as out:
            out.write(f"11-26 05:07:00 ET {message}\n")

    monkeypatch.setattr(chain, "note", note)

    assert chain.finish({}, state) is False
    text = state.read_text()
    assert not chain.load_complete(text)
    assert "finish stopped:" in text and "rc=1" in text


def test_a_failed_links_build_makes_the_finish_command_exit_non_zero(tmp_path, monkeypatch):
    """`--finish`'s exit code is what the activity worker reports to the state machine, and so what `load.sh` exits with."""
    (tmp_path / "worker.env").write_text("")
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "finish-fails")
    monkeypatch.syspath_prepend(str(ROOT / "skills/data-operations/scripts"))
    import readiness

    monkeypatch.setattr(readiness, "image_commit", lambda root: "0" * 40)
    monkeypatch.setattr(readiness, "gate", lambda *a: None)
    monkeypatch.setattr(chain.subprocess, "Popen", lambda *a, **k: None)
    monkeypatch.setattr(chain, "run", lambda args, env, log=None: 1 if "links" in args else 0)
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--finish"])
    assert chain.main() == 1
    assert not chain.load_complete((tmp_path / "chain-finish-fails.log").read_text())


def test_a_running_subpipelines_minutes_are_read_from_the_state_file_so_a_scheduler_restart_does_not_reset_them():
    text = ("11-23 10:00:00 ET company attempt 1 start\n11-23 11:00:00 ET gleif attempt 1 start\n"
            "11-23 11:30:00 ET gleif attempt 2 start\n11-23 11:45:00 ET person attempt 1 start\n")
    now = chain.datetime(2026, 11, 23, 12, 0, tzinfo=chain.ZoneInfo("America/New_York"))
    used = chain.minutes_running(text, {"gleif", "person", "never-started"}, now)
    assert used == {"gleif": 60.0, "person": 15.0}  # from the first attempt's start, none for a subpipeline with no start line


SESSION_ROWS = [  # (application_name, state, wait_event_type, wait_event, seconds since its last state change, statement)
    ("chain-nport-security-silver", "active", "IO", "DataFileRead", 2.0, "INSERT INTO silver.nport_holding (a, b) VALUES (1, 2)"),
    ("chain-nport-security-silver", "idle in transaction", "Client", "ClientRead", 30.0, "SELECT x FROM silver.nport_holding WHERE y = 3"),
    ("chain-company-facts", "idle in transaction", "Client", "ClientRead", 1500.0, "update silver.company_fact set a = 1"),
    ("", "active", None, None, 1.0, "select 1"),  # a session no subpipeline owns
]


def test_the_sessions_of_each_subpipeline_are_read_from_their_tag_and_a_statement_is_named_by_its_verb_and_table_only():
    found = chain.summarize_sessions(SESSION_ROWS)
    assert set(found) == {"nport-security-silver", "company-facts"}
    mine = found["nport-security-silver"]
    assert (mine["active"], mine["idle_in_transaction"]) == (1, 1) and mine["changed_min"] == pytest.approx(2 / 60)
    assert mine["statement"] == "insert silver.nport_holding" and mine["wait"] == "IO:DataFileRead"
    assert "1" not in mine["statement"] and "VALUES" not in mine["statement"]  # never a value
    assert found["company-facts"]["changed_min"] == 25.0


def test_a_subpipeline_with_a_working_session_is_progressing_at_no_cpu_and_never_unclear():
    quiet = dict(log_age=120.0, cpu=0.0, lock_waiters=0)
    working = {"active": 1, "idle_in_transaction": 0, "lock_waiting": 0, "changed_min": 0.03, "statement": "insert silver.t", "wait": "IO:DataFileRead"}
    waiting = {"active": 0, "idle_in_transaction": 1, "changed_min": 25.0, "statement": "update silver.t", "wait": "Client:ClientRead"}
    assert chain.verdict_kind(**quiet, evidence=working) == "progressing"  # the work is the database's
    assert chain.verdict_kind(**quiet, evidence=waiting) == "stalled"  # idle in a transaction for 25 minutes
    assert chain.verdict_kind(**quiet, evidence=None) == "stalled"
    assert chain.verdict_kind(**{**quiet, "cpu": 40.0}, evidence=waiting) == "progressing"
    assert chain.verdict_kind(**{**quiet, "lock_waiters": 3}, evidence=working) == "progressing"  # its sessions work: the waiters are others'
    assert chain.verdict_kind(**{**quiet, "lock_waiters": 3}, evidence=None) == "stalled"  # no session of its own waits on a lock
    assert chain.verdict_kind(**{**quiet, "lock_waiters": 3}, evidence=LOCK_WAITING) == "locked"


@pytest.mark.parametrize("evidence, key_words", [
    ({"active": 1, "idle_in_transaction": 0, "changed_min": 0.03, "statement": "insert silver.t", "wait": "IO:DataFileRead"}, "disk"),
    ({"active": 0, "idle_in_transaction": 1, "changed_min": 25.0, "statement": "update silver.t", "wait": "Client:ClientRead"}, "client"),
    ({"active": 1, "idle_in_transaction": 0, "changed_min": 0.1, "statement": "update silver.t", "wait": "Lock:transactionid"}, "lock"),
    (None, "no database session"),
])
def test_every_verdict_comes_with_five_whys_and_the_fifth_names_a_cause_or_what_was_not_measured(evidence, key_words):
    why = chain.five_whys(name="s", kind="stalled", elapsed=90.0, bound=60, log_age=45.0, cpu=0.0, evidence=evidence)
    assert len(why) == 5 and key_words in " ".join(why).lower()
    assert all("unclear" not in line.lower() for line in why)


def test_a_loads_database_sessions_carry_the_subpipeline_name_as_their_application_name(monkeypatch):
    monkeypatch.delenv("PGAPPNAME", raising=False)
    assert chain.application_name("gleif") == "chain-gleif"


def test_every_subpipeline_of_a_lane_tags_its_own_loads_sessions_with_its_name(tmp_path, monkeypatch):
    """A lane runs its subpipelines in one process: each subpipeline's loads carry that subpipeline's name, so the stall verdict sees its sessions."""
    seen = {}
    monkeypatch.delenv("PGAPPNAME", raising=False)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "wait_for", lambda *a, **k: set())
    monkeypatch.setattr(chain, "admit", lambda want, gb, lock, **k: want)

    def load(subpipeline, env, log):
        seen[subpipeline["name"]] = env.get("PGAPPNAME")
        return 0, "Done: 1 documents loaded"

    monkeypatch.setattr(chain, "run_deliveries", load)
    shared = {"OTHER": "kept"}
    for name in ("first", "second"):
        assert chain.run_attempts({**_subpipeline(name), "workers": 1, "attempts": 1, "source": "s", "target": "t"}, shared,
                                  tmp_path / "state.log")
    assert seen == {"first": "chain-first", "second": "chain-second"}
    assert shared == {"OTHER": "kept"}


def test_a_plan_of_one_subpipeline_or_lane_plans_only_it(monkeypatch, tmp_path):
    """A plan of every subpipeline took over five minutes to answer for one."""
    (tmp_path / "worker.env").write_text("")
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    checked(monkeypatch, chain.subprocess, "Popen", lambda *a, **k: None)  # the wake lock
    planned = []
    checked(monkeypatch, chain, "plan", lambda subpipeline, env: planned.append(subpipeline["name"]) or "")
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--plan", "--only", "company"])
    assert chain.main() == 0 and planned == ["company"]
    planned.clear()
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--plan", "--lane", "1"])
    assert chain.main() == 0 and planned
    for lane in chain.lane_names(chain.lane_count(SUBPIPELINES))[1:]:
        monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--plan", "--lane", lane])
        assert chain.main() == 0
    assert sorted(planned) == sorted(s["name"] for s in SUBPIPELINES)  # the lanes together plan every subpipeline once


def test_a_plan_names_the_open_runs_a_load_would_finish_and_those_it_would_leave(monkeypatch):
    body = '{"documents": 7, "bundles": 2, "blocked": null, "finishable_runs": ["a", "b"], "left_as_they_are": {"c": "why"}}'
    checked(monkeypatch, chain.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": body, "stderr": ""})())
    assert chain.plan(BY_NAME["company"], {}) == "documents 7 bundles 2 blocked None open runs: 2 to finish first, 1 left"


@pytest.mark.parametrize("argv", [["--only", "company"], ["--finish"], ["--auto"]])
def test_a_load_started_from_a_checkout_is_refused_before_the_gate(monkeypatch, tmp_path, capsys, argv):
    """Operator: "we must not be run the next load from a worktree". Only the loader image, which carries the commit CI
    built it from, starts, resumes or finishes a load; a plan still reads from anywhere."""
    (tmp_path / "worker.env").write_text("")
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.syspath_prepend(str(ROOT / "skills/data-operations/scripts"))  # as the script finds it, beside itself
    import readiness

    checked(monkeypatch, readiness, "gate", lambda *a: pytest.fail("a checkout is refused before the gate"))
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", *argv])
    assert chain.main() == 2
    assert "infra/load-pipeline/load.sh" in capsys.readouterr().err


def test_a_subpipeline_whose_needed_subpipeline_failed_in_another_lane_stops_at_once_and_never_waits(tmp_path, monkeypatch):
    """Lanes run at once in the pipeline: a subpipeline waiting on a failed subpipeline of another lane waited forever, holding its lane
    until the state machine's timeout. It stops, names what blocked it, and counts as failed for the subpipelines after it."""
    state = tmp_path / "state.log"
    state.write_text("11-23 07:00:00 ET a1 attempt 1 start\n11-23 07:02:00 ET a1 stopped: the same failure came back\n")
    monkeypatch.setattr(chain.time, "sleep", lambda s: pytest.fail("a subpipeline blocked by a failed subpipeline never waits"))
    assert chain.wait_for(_subpipeline("b1", waits=["a1"]), state, poll=0) == {"a1"}
    assert "b1 stopped: blocked by a1" in state.read_text() and chain.failed_subpipelines(state) == {"a1", "b1"}


def test_a_subpipeline_out_of_attempts_counts_as_failed_for_the_subpipelines_that_need_it(tmp_path):
    state = tmp_path / "state.log"
    chain.note("a1 attempt 1 start", state)
    chain.note(chain.out_of_attempts("a1", 1), state)
    assert chain.failed_subpipelines(state) == {"a1"}


def test_a_lane_goes_on_with_other_ready_subpipelines_after_a_failure_and_stops_only_what_waits_on_it(tmp_path, monkeypatch):
    state = tmp_path / "state.log"
    subpipelines = [_subpipeline("a1", minutes=90), _subpipeline("a2", waits=["a1"]), _subpipeline("a3", minutes=30)]
    ran = []

    def attempt(subpipeline, env, state, share=None, give_back=False, granted=None):
        ran.append(subpipeline["name"])
        chain.note(f"{subpipeline['name']} " + ("stopped: it broke" if subpipeline["name"] == "a1" else "done: Done"), state)
        return subpipeline["name"] != "a1"
    checked(monkeypatch, chain, "run_attempts", attempt)
    checked(monkeypatch, chain, "external_loads", lambda: set())
    chain.begin_load(state)
    assert chain.run_lane(subpipelines, {}, state, "1") is False
    assert ran == ["a1", "a3"] and "a2 stopped: blocked by a1" in state.read_text()
    assert chain.failed_subpipelines(state) == {"a1", "a2"}


def test_a_failure_of_an_earlier_load_does_not_stop_a_subpipeline_of_this_one(tmp_path):
    """A rerun reuses the run's state file: a subpipeline that failed before and is about to run again is no failure of this load."""
    state = tmp_path / "state.log"
    state.write_text("11-23 07:00:00 ET a1 attempt 1 start\n11-23 07:02:00 ET a1 stopped: the same failure came back\n")
    chain.begin_load(state)
    assert chain.failed_subpipelines(state) == set()
    chain.note("a2 stopped: blocked by a1", state)
    assert chain.failed_subpipelines(state) == {"a2"}


def test_a_named_subpipeline_whose_needed_subpipeline_is_not_done_stops_and_never_waits_for_a_subpipeline_not_in_its_run(tmp_path, monkeypatch):
    state = tmp_path / "state.log"
    state.write_text("")
    monkeypatch.setattr(chain.time, "sleep", lambda s: pytest.fail("a subpipeline named alone never waits on another"))
    assert chain.wait_for(_subpipeline("b1", waits=["a1"]), state, poll=0, others_run=False) == {"a1"}
    assert "b1 stopped: blocked by a1" in state.read_text()


def test_a_lane_that_breaks_records_the_subpipeline_it_held_as_stopped(tmp_path, monkeypatch):
    state = tmp_path / "state.log"
    subpipelines = [_subpipeline("a1"), _subpipeline("a2")]

    def broken(subpipeline, env, state, share=None, give_back=False, granted=None):
        raise RuntimeError("the worker broke")
    checked(monkeypatch, chain, "run_attempts", broken)
    checked(monkeypatch, chain, "external_loads", lambda: set())
    chain.begin_load(state)
    with pytest.raises(RuntimeError):
        chain.run_lane(subpipelines, {}, state, "1")
    assert chain.failed_subpipelines(state) == {"a1"}  # a2 is left for another lane


def test_named_subpipelines_come_with_every_subpipeline_they_wait_for_so_none_is_refused():
    """Measured: an execution that named five subpipelines was refused in 44 seconds because they waited on four subpipelines it did
    not name. The closure names each subpipeline after what it waits for, and nothing else."""
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1", waits=["a2"]), _subpipeline("c1", waits=["b1", "a1"]),
             _subpipeline("d1")]
    named = chain.with_waits(subpipelines, ["c1"])
    assert named == ["a2", "b1", "a1", "c1"]
    assert chain.wait_problems(subpipelines, named=named) == []
    assert chain.with_waits(subpipelines, ["b1", "a2"]) == ["a2", "b1"]
    assert chain.with_waits(subpipelines, ["nothing"]) == ["nothing"]


@pytest.mark.parametrize("option", ["--subpipelines", "--steps"])
def test_named_subpipeline_closure_uses_the_step_functions_input_contract(option, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--closure", option, "nport-fund"])
    assert chain.main() == 0
    assert json.loads(capsys.readouterr().out) == {"steps": ["nport-registrant", "nport-fund"]}


def test_a_load_whose_subpipeline_would_wait_on_what_cannot_come_is_refused_before_any_subpipeline_runs():
    """Measured: named subpipelines ran six loads, then one waited on a subpipeline not in the run, and would have until its timeout.
    Every wait is checked before the first subpipeline: a needed subpipeline that does not exist, a later subpipeline of its own lane, or, for
    named subpipelines, a subpipeline neither done nor earlier in the run."""
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1", waits=["a2"]), _subpipeline("c1", waits=["b1"])]
    assert chain.wait_problems(subpipelines) == []
    assert chain.wait_problems(subpipelines, named=["a1", "a2", "b1"]) == []
    assert chain.wait_problems(subpipelines, named=["b1"], done={"a2"}) == []
    assert chain.wait_problems(subpipelines, named=["a1", "c1"]) == ["c1 needs b1: not done, and not before it in this run"]
    assert chain.wait_problems(subpipelines, named=["b1", "a2"]) == ["b1 needs a2: not done, and not before it in this run"]
    assert chain.wait_problems(subpipelines, named=["x9"]) == ["x9: no such subpipeline"]
    ghost = [*subpipelines, _subpipeline("d1", waits=["nope"])]
    assert chain.wait_problems(ghost) == ["d1 needs nope: no such subpipeline"]
    deadlock = [_subpipeline("a1", waits=["b1"]), _subpipeline("b1", waits=["a1"])]
    assert chain.wait_problems(deadlock) == ["the subpipelines cannot finish: a1, b1 wait on each other"]


def test_begin_refuses_a_load_with_a_wait_problem_and_marks_no_start(tmp_path, monkeypatch, capsys):
    state = tmp_path / "state.log"
    subpipelines = [_subpipeline("a1"), _subpipeline("b1", waits=["a1"])]
    assert chain.begin(subpipelines, state, named=["b1"]) == 2
    assert "b1 needs a1" in capsys.readouterr().err and not state.exists()
    assert chain.begin(subpipelines, state, named=["a1", "b1"]) == 0 and chain.LOAD_BEGINS in state.read_text()
    state.unlink()
    assert chain.begin(subpipelines, state, named=["a1", "b1"], plan=True) == 0 and not state.exists()  # a plan writes nothing


def test_a_subpipeline_this_load_runs_is_done_only_once_this_load_finishes_it(tmp_path):
    """A subpipeline done by an earlier load satisfies a subpipeline that needs it only when this load does not run it again: a subpipeline this
    load runs again (a changed rule) is done when this load says so, so nothing reads it before then."""
    state = tmp_path / "state.log"
    chain.note("a1 done: Done: 0 documents loaded", state)
    chain.note("b1 done: Done: 0 documents loaded", state)
    chain.begin_load(state, ["b1", "c1"])
    assert chain.done_subpipelines(state) == {"a1"}  # b1 runs again in this load
    chain.note("b1 done: Done: 3 documents loaded", state)
    assert chain.done_subpipelines(state) == {"a1", "b1"}
    chain.begin_load(state)  # every subpipeline
    assert chain.done_subpipelines(state) == set()


def test_a_lane_whose_process_ended_without_its_notes_has_the_subpipeline_it_held_recorded_stopped(tmp_path):
    """A lane killed by a signal writes nothing: the worker records the subpipeline it held, so no subpipeline waits on it."""
    state = tmp_path / "state.log"
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("b1")]
    chain.begin_load(state)
    for name, lane in (("a1", "1"), ("a2", "1"), ("b1", "2")):
        chain.note(f"{name} taken by lane {lane}", state)
    chain.note("a1 done: Done: 1 documents loaded", state)
    chain.mark_lane_stopped(subpipelines, state, "1")
    assert chain.failed_subpipelines(state) == {"a2"}


def test_the_whole_chain_in_file_order_is_refused_when_a_subpipeline_waits_on_a_later_one(tmp_path, capsys):
    subpipelines = [_subpipeline("a1", waits=["b1"]), _subpipeline("b1")]
    assert chain.wait_problems(subpipelines, named=[s["name"] for s in subpipelines]) == [
        "a1 needs b1: not done, and not before it in this run"]


def test_a_load_started_by_the_loader_image_is_read_from_its_command_line(monkeypatch):
    """In the image the command is `edgar-warehouse` written as a python one-liner, so no line holds `edgar-warehouse load `."""
    line = ("python -c import sys; from edgar_warehouse.cli import main; sys.exit(main()) "
            "load --source one --target mastering --workers 3 --capture /c")
    monkeypatch.setattr(chain.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": line + "\n"})())
    assert chain.external_loads() == {("one", "mastering")}
    assert chain.load_workers(f"4 1 0:01 100 {line}", "one", "mastering") == 3

def _chain_with_sources(tmp_path, subpipelines, inputs):
    """A load jobs file and a sources folder whose `<source>/inputs.yaml` hold the named deliveries."""
    (tmp_path / "chain.yaml").write_text(yaml.safe_dump({"capture_label": "l", "subpipelines": subpipelines}))
    for source, body in inputs.items():
        (tmp_path / "sources" / source).mkdir(parents=True)
        (tmp_path / "sources" / source / "inputs.yaml").write_text(yaml.safe_dump(body, sort_keys=False))
    return tmp_path / "chain.yaml", tmp_path / "sources"


def test_a_subpipeline_names_its_input_and_the_source_holds_the_folder(tmp_path):
    path, sources = _chain_with_sources(tmp_path, [
        {"name": "a", "source": "s", "target": "t", "input": "d2", "minutes": 1},
        {"name": "b", "source": "s", "target": "t", "input": "d1", "minutes": 1},
        {"name": "c", "source": "p", "target": "t", "minutes": 1}], {
        "s": {"inputs": {"d1": {"folder": "s/d1"}, "d2": {"folder": "s/d2"}}},
        "p": {"inputs": {"only": {"folder": "p/only"}}}})
    got = {s["name"]: [(one["capture"], one["capture_run"]) for one in chain.loads(s)] for s in chain.load_jobs(path, sources)}
    assert got == {"a": [("s/d2", "l-a-d2")], "b": [("s/d1", "l-b-d1")], "c": [("p/only", "l-c-only")]}


def several(tmp_path):
    path, sources = _chain_with_sources(tmp_path, [
        {"name": "first", "source": "p", "target": "t", "minutes": 1},
        {"name": "a", "source": "s", "target": "t", "minutes": 5, "attempts": 2, "workers": 1, "bundles": 1}], {
        "s": {"inputs": {"d2": {"folder": "s/d2"}, "d1": {"folder": "s/d1", "capture_name": "old"}}},
        "p": {"inputs": {"only": {"folder": "p/only"}}}})
    return chain.load_jobs(path, sources)[1]


def test_a_subpipeline_loads_every_delivery_of_its_source_in_the_files_order_each_under_its_own_run_and_place(tmp_path):
    subpipeline = several(tmp_path)
    assert [(o["capture"], o["capture_run"], o["position"], o["minutes"]) for o in chain.loads(subpipeline)] == [
        ("s/d2", "l-a-d2", 1, 5), ("s/d1", "l-a-old", 2, 5)]
    assert subpipeline["minutes"] == 10  # the bound of the subpipeline is all its deliveries'


@pytest.mark.parametrize("codes, ran, code, done", [
    ([0, 0], ["l-a-d2", "l-a-old"], 0, "Done: 2 documents loaded, 4 already loaded before, in 2 deliveries"),
    ([1], ["l-a-d2"], 1, "Done: 1 documents loaded, 2 already loaded before")])
def test_a_subpipeline_runs_its_deliveries_in_one_log_and_stops_at_the_first_that_does_not_finish(tmp_path, monkeypatch, codes, ran, code, done):
    called = []

    def run(args, env, log, append=False):
        called.append(args[args.index("--capture-run") + 1])
        assert append
        with log.open("a") as handle:
            handle.write("Bundle 1/3: 1 of 1 documents to load\n  run x complete in 1 min\nDone: 1 documents loaded, 2 already loaded before\n")
        return codes[len(called) - 1]

    monkeypatch.setattr(chain, "run", run)
    got, text = chain.run_deliveries(several(tmp_path), {}, tmp_path / "log")
    assert (called, got, chain.done_line(text)) == (ran, code, done)
    assert chain.bundle_progress(text) == (1, 3)  # of the delivery it is at, never every delivery's against the last one's total


def test_a_revision_is_its_deliverys_never_the_subpipelines(tmp_path):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 1, "revision": 1}],
                                        {"s": {"inputs": {"d1": {"folder": "s/d1"}, "d2": {"folder": "s/d2"}}}})
    with pytest.raises(ValueError, match="belongs to one file"):
        chain.load_jobs(path, sources)


def test_a_deliverys_facts_and_revision_are_its_own_beside_the_subpipelines(tmp_path):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 1, "facts": {"mode": "default"}}],
                                        {"s": {"inputs": {"d1": {"folder": "s/d1", "facts": {"day": "x", "of another target": "y"}, "revision": 4}, "d2": {"folder": "s/d2"}}}})
    (sources / "s" / "source.yaml").write_text(yaml.safe_dump({"bookkeeping": {"targets": {"t": {"run": {"facts": ["day", "mode"]}}}}}))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert [(one["facts"], one.get("revision")) for one in chain.loads(subpipeline)] == [({"mode": "default", "day": "x"}, 4), ({"mode": "default"}, None)]


def test_the_load_jobs_hold_nothing_of_one_file():
    """A file's date, count or revision is beside its folder in `inputs.yaml`; the load jobs hold only how a target is loaded."""
    body = files.combined(ROOT / "rules/load-jobs.yaml")
    company = {"capture_run": "fresh-v1-company", "catalog_run": "fresh-v1-catalog", "load_mode": "default"}
    assert [(s["name"], s.get("facts")) for s in body["subpipelines"] if s.get("facts")] == [
        ("company", company), ("company-named", company)]  # the same source's load, its named deliveries alone
    assert not [s["name"] for s in body["subpipelines"] if "revision" in s]


def test_no_subpipeline_or_input_of_the_load_jobs_names_a_date():
    """A load is decoupled from its file: a new month or quarter is a line of the source's inputs, never a new subpipeline."""
    dated = re.compile(r"(19|20)\d\d|q[1-4]\b|-\d\d$")
    assert [s["name"] for s in SUBPIPELINES if dated.search(s["name"]) or dated.search(str(s.get("input", "")))] == []


def test_the_capture_runs_stay_as_the_store_was_loaded():
    """A capture run is an input of its records: a new one processes every file again."""
    runs = {one["capture_run"] for subpipeline in SUBPIPELINES for one in chain.loads(subpipeline)}
    single = {"fresh-v1-" + subpipeline["name"] for subpipeline in SUBPIPELINES if len(subpipeline["deliveries"]) == 1}
    assert single <= runs  # a delivery added beside one of these must not rename it: its `capture_name` is empty
    assert {"fresh-v1-ncen-fund-2025q4", "fresh-v1-ncen-fund-2026q3", "fresh-v1-adv-mastering-03", "fresh-v1-adv-silver-06",
            "fresh-v1-adv-funds-03", "fresh-v1-adv-fund-advisers-06", "fresh-v1-adv-custodians-06", "fresh-v1-gleif",
            "fresh-v1-openfigi-answers", "fresh-v1-openfigi-tickers"} <= runs


@pytest.mark.parametrize("subpipeline, inputs, words", [
    ({"input": "nope"}, {"d1": {"folder": "s/d1"}}, "no input"),
    ({}, {}, "names no input"),
    ({"input": "d1"}, {"d1": {"folder": "s/d1", "root": "elsewhere"}}, "root"),
    ({"input": "d1"}, {"d1": {"folder": "/abs/path"}}, "folder"),
    ({"input": ["d1", "nope"]}, {"d1": {"folder": "s/d1"}}, "no input 'nope'"),
    ({"input": []}, {"d1": {"folder": "s/d1"}}, "a name or a list of names"),
    ({"input": "d1"}, {"d1": {"folders": "s/d-*", "folder": "s/d1"}}, "belong to one folder"),
    ({"input": "d1"}, {"d1": {"folders": "s/d1"}}, "folders must be"),
    ({"input": "d1"}, {"d1": {"folders": "s/d-*", "root": "elsewhere"}}, "states a root")])
def test_an_input_that_cannot_be_resolved_is_refused_by_name(tmp_path, subpipeline, inputs, words):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 1, **subpipeline}],
                                        {"s": {"inputs": inputs}})
    with pytest.raises(ValueError, match=words):
        chain.load_jobs(path, sources)


def dated(captures: Path, folder: str, delivery: dict | None = None) -> None:
    """A complete invented capture folder, with what its `delivery.json` states."""
    (captures / folder).mkdir(parents=True)
    (captures / folder / "receipts.jsonl").write_text("{}\n")
    if delivery is not None:
        (captures / folder / "delivery.json").write_text(json.dumps(delivery))


def test_a_pattern_is_one_delivery_a_complete_folder_in_name_order_each_with_its_run_facts_and_revision(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}], {"s": {"inputs": {
        "all": {"folder": "s/all", "capture_name": ""},
        "daily": {"folders": "s/daily-*", "facts": {"seen": "entry", "kind": "daily"}}}}})
    (sources / "s" / "source.yaml").write_text(yaml.safe_dump({"bookkeeping": {"targets": {"t": {"run": {"facts": ["seen", "kind"]}}}}}))
    captures = tmp_path / "captures"
    dated(captures, "s/daily-20261202", {"facts": {"seen": "2026-12-02T11:00:00+00:00", "of another target": "x"}, "revision": 20261202})
    dated(captures, "s/daily-20261130", {"revision": 20261130})
    (captures / "s" / "daily-20261203").mkdir()  # a capture still writing: no receipts yet
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert [(o["delivery"], o["capture"], o["capture_run"], o["facts"], o.get("revision"), o["position"]) for o in chain.loads(subpipeline)] == [
        ("all", "s/all", "l-a", {}, None, 0),
        ("daily-20261130", "s/daily-20261130", "l-a-daily-20261130", {"seen": "entry", "kind": "daily"}, 20261130, 1),
        ("daily-20261202", "s/daily-20261202", "l-a-daily-20261202", {"seen": "2026-12-02T11:00:00+00:00", "kind": "daily"}, 20261202, 2)]
    assert subpipeline["minutes"] == 6


def test_a_patterns_revision_is_a_floor_under_each_folders_own(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}],
                                        {"s": {"inputs": {"daily": {"folders": "s/daily-*", "revision": 20261201}}}})
    captures = tmp_path / "captures"
    dated(captures, "s/daily-20261130", {"revision": 20261130})
    dated(captures, "s/daily-20261201", {"facts": {}})
    dated(captures, "s/daily-20261202", {"revision": 20261202})
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert [(o["delivery"], o.get("revision")) for o in chain.loads(subpipeline)] == [
        ("daily-20261130", 20261201), ("daily-20261201", 20261201), ("daily-20261202", 20261202)]


def test_a_pattern_input_leaves_out_the_folders_it_names_as_an_exception(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}],
                                        {"s": {"inputs": {"daily": {"folders": "s/daily-*", "except": ["daily-20261130"]}}}})
    captures = tmp_path / "captures"
    dated(captures, "s/daily-20261130", {"revision": 1})
    dated(captures, "s/daily-20261201", {"revision": 2})
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert [o["delivery"] for o in chain.loads(subpipeline)] == ["daily-20261201"]


def test_a_subpipeline_whose_pattern_finds_no_complete_folder_has_no_delivery_plans_none_and_loads_nothing(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}],
                                        {"s": {"inputs": {"daily": {"folders": "s/daily-*"}}}})
    monkeypatch.setattr(chain, "CAPTURES", str(tmp_path / "captures"))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert (chain.loads(subpipeline), subpipeline["minutes"]) == ([], 0)
    checked(monkeypatch, chain.subprocess, "run", lambda *a, **k: pytest.fail("a subpipeline with no delivery runs no command"))
    assert chain.plan(subpipeline, {}) == "no delivery: no complete folder matches its inputs"
    code, text = chain.run_deliveries(subpipeline, {}, tmp_path / "log")
    assert (code, chain.done_line(text)) == (0, "Done: 0 documents loaded, 0 already loaded before: no complete folder matches its inputs")


def test_a_subpipeline_may_name_several_inputs_and_takes_them_in_its_own_order(tmp_path):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "input": ["d2", "d1"], "minutes": 1}],
                                        {"s": {"inputs": {"d1": {"folder": "s/d1"}, "d2": {"folder": "s/d2"}, "d3": {"folder": "s/d3"}}}})
    assert [one["capture"] for one in chain.loads(chain.load_jobs(path, sources)[0])] == ["s/d2", "s/d1"]


def test_a_pattern_whose_folders_each_replace_the_one_before_takes_the_newest_alone(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}],
                                        {"s": {"inputs": {"daily": {"folders": "s/daily-*", "newest": True}}}})
    captures = tmp_path / "captures"
    for day, revision in (("20261201", 1), ("20261202", 2)):
        dated(captures, f"s/daily-{day}", {"revision": revision})
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    (subpipeline,) = chain.load_jobs(path, sources)
    assert [(one["capture"], one["capture_run"], one["revision"]) for one in chain.loads(subpipeline)] == [
        ("s/daily-20261202", "l-a-daily-20261202", 2)]
    assert subpipeline["minutes"] == 2


def test_a_dated_folder_that_states_no_delivery_stops_the_load_by_name(tmp_path, monkeypatch):
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2}],
                                        {"s": {"inputs": {"daily": {"folders": "s/daily-*"}}}})
    dated(tmp_path / "captures", "s/daily-20261201")
    monkeypatch.setattr(chain, "CAPTURES", str(tmp_path / "captures"))
    with pytest.raises(ValueError, match="s/daily-20261201 holds receipts and no delivery.json"):
        chain.load_jobs(path, sources)


@pytest.mark.parametrize("subpipeline, observed", [("company", "2026-12-01T11:00:00+00:00"), ("person", None),
                                            ("ipo", "2026-12-01T11:00:00+00:00"), ("13f-filings", None)])
def test_each_load_of_the_company_submissions_takes_each_complete_daily_folder_after_its_own(tmp_path, monkeypatch, subpipeline, observed):
    captures = tmp_path / "captures"
    dated(captures, "sec.submissions.company/daily-20261130", {"facts": {"observed_at": "2026-12-01T11:00:00+00:00"}, "revision": 20261130})
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    loads = chain.loads({job["name"]: job for job in chain.load_jobs()}[subpipeline])
    assert [(one["capture"], one["capture_run"], one["facts"].get("observed_at"), one.get("revision")) for one in loads][1:] == [
        ("sec.submissions.company/daily-20261130", f"fresh-v1-{subpipeline}-daily-20261130", observed, 20261130)]


def test_the_chain_file_holds_no_capture_folder_and_every_source_holds_its_own_inputs():
    text = "".join(path.read_text() for path in [ROOT / "rules/load-jobs.yaml", *sorted((ROOT / "rules").glob("load-jobs.*.yaml"))])
    assert not re.search(r"^\s*capture(_root)?:", text, re.M)
    assert all((ROOT / "sources" / s["source"] / "inputs.yaml").exists() for s in SUBPIPELINES)


@pytest.mark.parametrize("subpipeline", SUBPIPELINES, ids=lambda subpipeline: subpipeline["name"])
def test_each_subpipeline_resolves_to_the_folder_its_source_names(subpipeline):
    inputs = files.load(files.sources_root() / subpipeline["source"] / files.INPUTS)["inputs"]
    selected = subpipeline.get("input", list(inputs))
    names = [selected] if isinstance(selected, str) else selected
    # Dated patterns find no folders in CAPTURES; their discovery has separate cases.
    expected = [inputs[name]["folder"] for name in names if "folder" in inputs[name]]
    assert [one["capture"] for one in chain.loads(subpipeline)] == expected


def test_the_load_jobs_are_named_load_jobs_everywhere_a_reader_looks():
    """What the load runs is its load jobs: no tracked file names the old `load chain` or speaks of its chain, file or subpipelines (tickets keep
    their history; the `chain-<RUN>.log` state files and `chain store` / `chain done` lines keep theirs, since a store's state is read by them)."""
    import subprocess

    old = re.compile(r"load[-_ ]chain|chain_subpipelines|chain file|chain subpipelines?\b|the chain's|chain state|whole chain|runs the chain|chain ended|chain stops|jobs's")
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    named = [name for name in tracked if name and not name.startswith((".scratch/", "crates/")) and name != "uv.lock"
             and name != "tests/unit/test_load_jobs.py" and (ROOT / name).is_file()
             and old.search((ROOT / name).read_text(errors="ignore"))]
    assert named == []


def test_a_forced_run_gives_every_load_force_publish_and_an_ordinary_run_gives_none(monkeypatch):
    subpipeline = {"name": "x", "source": "s", "target": "t", "capture": "a/b", "workers": 2, "bundles": 3, "minutes": 5, "capture_run": "l-x"}
    monkeypatch.delenv(chain.FORCE, raising=False)
    assert "--force" not in chain.arguments(subpipeline)
    monkeypatch.setenv(chain.FORCE, "2026-11-23T20:00:00Z")
    forced = chain.arguments(subpipeline)
    assert forced[-5:] == ["--force", "--as-of", "2026-11-23T20:00:00Z", "--revision", "2026112320000000000"]
    assert chain.arguments(subpipeline) == forced  # an attempt that follows one stopped at its bound names the same run


def test_a_forced_load_is_named_by_a_time_in_the_form_the_engine_reads():
    """The engine names a forced run `<run>+force-<digits of its time>`: one time for all attempts, so an attempt stopped at its
    bound (`minutes`) carries on in the same run instead of starting a run of its own."""
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", chain.forced_at())


@pytest.mark.parametrize("flag", ["--finish", "--list", "--status", "--begin", "--plan"])
def test_force_is_refused_where_there_is_no_document_to_force(monkeypatch, capsys, flag):
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--force", flag])
    monkeypatch.delenv(chain.FORCE, raising=False)
    assert chain.main() == 2
    assert "--force goes with loads" in capsys.readouterr().err


def test_a_forced_load_is_a_new_publication_with_a_revision_above_the_one_the_file_gives(monkeypatch):
    """The first forced load of a store stopped 3 of its first jobs with "Source native revision has contradictory publications":
    the run name changed under the revision the file (or the delivery's date) gave. A forced load gives one revision of its own."""
    subpipeline = {"name": "x", "source": "s", "target": "t", "capture": "a/b", "workers": 2, "bundles": 3, "minutes": 5,
            "capture_run": "l-x", "revision": 1}
    monkeypatch.delenv(chain.FORCE, raising=False)
    assert chain.arguments(subpipeline)[chain.arguments(subpipeline).index("--revision") + 1] == "1"
    monkeypatch.setenv(chain.FORCE, "2026-11-24T12:19:19Z")
    args = chain.arguments(subpipeline)
    assert args.count("--revision") == 1 and args[args.index("--revision") + 1] == "2026112412191900000"


@pytest.mark.parametrize("capacity, widest, carried, limit", [("local", 2, 8, "memory"), ("aws-large", 2, 8, "vcpu"),
                                                              ("aws-medium", 4, 4, "vcpu"), ("aws-small", 1, 2, "memory")])
def test_a_compute_carries_the_workers_its_memory_and_vcpus_allow_and_names_which_sets_the_limit(monkeypatch, capacity, widest, carried, limit):
    monkeypatch.setattr(chain.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(chain, "physical_gb", lambda: 8.0)  # `local` carries half of it: 4 GB, so 8 workers of half a gigabyte
    monkeypatch.setattr(chain, "in_container", lambda: False)
    subpipelines = [{"name": "a1", "workers": 2}, {"name": "a2", "workers": 8},
             {"name": "b1", "workers": widest}, {"name": "c1", "workers": 1}]
    # the workers a compute carries are its memory in worker-sized shares, at most four to a vCPU (the range a subpipeline's workers follow)
    assert chain.worker_budget(subpipelines, capacity) == {"workers": carried, "limit": limit}


def test_the_hosted_load_has_a_lane_for_each_worker_its_store_carries(capsys, monkeypatch):
    monkeypatch.setenv("LOAD_STORE", "hosted")
    monkeypatch.setattr(chain.os, "cpu_count", lambda: 16)
    monkeypatch.setattr(chain, "physical_gb", lambda: 32.0)
    monkeypatch.setattr(chain, "in_container", lambda: True)
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--lane-count"])
    assert chain.main() == 0 and int(capsys.readouterr().out) == chain.store_workers()
    script = (ROOT / "infra/load-pipeline/load.sh").read_text()
    assert "--lane-count" in script and 'MaxConcurrency = $n' in script


def test_a_load_has_the_lanes_its_limits_state_never_more_than_it_has_subpipelines():
    twenty = [{"name": f"s{n}"} for n in range(20)]
    assert chain.lane_names(chain.lane_count(twenty, stated=16)) == [str(n) for n in range(1, 17)]
    assert chain.lane_count(twenty[:3], stated=16) == 3


def test_a_lanes_share_of_the_workers_follows_the_lanes_the_limits_state(tmp_path, monkeypatch):
    limits = tmp_path / "limits.json"
    limits.write_text('{"lanes": 16}')
    monkeypatch.setenv("LOAD_LIMITS", str(limits))
    monkeypatch.setattr(chain, "STARTED_LANES", {})
    monkeypatch.setattr(chain, "carried", lambda subpipelines, capacity="local": (32, "store"))
    checked(monkeypatch, chain, "external_loads", lambda: set())
    subpipelines = [_subpipeline(f"s{n}") for n in range(20)]
    state = tmp_path / "state.log"
    chain.begin_load(state)
    for lane in chain.lane_names(chain.load_lanes(subpipelines)):
        assert chain.take(subpipelines, state, lane)[0] is not None
    assert chain.load_lanes(subpipelines) == 16
    assert chain.lane_share(subpipelines, state) == 2  # thirty-two workers over sixteen lanes


def test_lanes_take_different_ready_subpipelines_and_share_the_workers_until_ready_subpipelines_run_out(tmp_path, monkeypatch):
    monkeypatch.setattr(chain, "carried", lambda subpipelines, capacity="local": (8, "store"))
    checked(monkeypatch, chain, "external_loads", lambda: set())
    subpipelines = [_subpipeline(f"s{n}") for n in range(1, 13)]
    state = tmp_path / "state.log"
    chain.begin_load(state)
    taken = [chain.take(subpipelines, state, lane)[0]["name"] for lane in chain.lane_names(8)]
    assert len(set(taken)) == 8  # every lane has a subpipeline of its own at once
    assert chain.lane_share(subpipelines, state) == 1  # eight lanes, eight workers
    for name in (*taken, "s9", "s10", "s11"):
        chain.note(f"{name} done: Done", state)
    assert chain.lane_share(subpipelines, state) == 8  # one subpipeline left: it gets all it asks for


def test_a_paused_lane_takes_nothing_while_another_does(tmp_path, monkeypatch):
    checked(monkeypatch, chain, "external_loads", lambda: set())
    subpipelines = [_subpipeline("a1"), _subpipeline("a2")]
    state = tmp_path / "state.log"
    chain.begin_load(state)
    chain.load_limits.keep(state, {"paused_lanes": ["1"]})
    assert chain.take(subpipelines, state, "1") == (None, True)
    assert chain.take(subpipelines, state, "2")[0]["name"] == "a1"


def test_seven_free_lanes_each_take_a_subpipeline_when_thirty_five_are_ready(tmp_path, monkeypatch):
    state = tmp_path / "state.log"
    lanes = chain.lane_names(8)
    finished = [_subpipeline(f"finished-{lane}") for lane in lanes[1:]]
    ready = [_subpipeline(f"ready-{number}") for number in range(35)]
    subpipelines = [_subpipeline("running"), *finished, *ready]
    checked(monkeypatch, chain, "external_loads", lambda: {(subpipelines[0]["source"], subpipelines[0]["target"])})
    chain.begin_load(state)
    chain.note("running taken by lane 1", state)
    for lane, subpipeline in zip(lanes[1:], finished):
        chain.note(f"{subpipeline['name']} taken by lane {lane}", state)
        chain.note(f"{subpipeline['name']} done: Done", state)

    assigned = {}
    for lane in lanes[1:]:
        subpipeline, _ = chain.take(subpipelines, state, lane)
        assert subpipeline is not None, f"Free lane {lane} left ready subpipelines untaken"
        assigned[subpipeline["name"]] = subpipeline["lane"]

    assert list(assigned.values()) == lanes[1:]
    assert assigned.keys() <= {subpipeline["name"] for subpipeline in ready}


def test_each_job_of_a_forced_load_publishes_its_own_revision_so_a_sources_quarters_never_clash(monkeypatch):
    """A forced load stopped two N-CEN jobs with "contradictory publications": every job of the run
    carried one revision, and the second quarter of a source published other content under the first quarter's revision."""
    monkeypatch.setenv(chain.FORCE, "2026-11-24T12:19:19Z")
    first = {"name": "q4", "source": "s", "target": "t", "capture": "a/b", "workers": 2, "bundles": 1, "minutes": 5, "capture_run": "l-q4", "position": 11}
    second = {**first, "name": "q1", "capture_run": "l-q1", "position": 12}
    revisions = [a[a.index("--revision") + 1] for a in (chain.arguments(first), chain.arguments(second))]
    assert revisions == ["2026112412191900011", "2026112412191900012"] and revisions[0] < revisions[1]
    assert all(one["position"] == place for place, one in enumerate(one for subpipeline in chain.load_jobs() for one in chain.loads(subpipeline)))


def test_a_later_forced_load_publishes_above_an_earlier_one_however_many_deliveries_come_before(monkeypatch):
    """Each daily folder adds a delivery before every later one. The engine orders revisions by length, then digits, so every
    place has one width."""
    subpipeline = {"name": "x", "source": "s", "target": "t", "capture": "a/b", "workers": 2, "bundles": 1, "minutes": 5, "capture_run": "l-x"}

    def revision(at: str, position: int) -> int:
        monkeypatch.setenv(chain.FORCE, at)
        given = chain.arguments({**subpipeline, "position": position})
        return int(given[given.index("--revision") + 1])
    assert revision("2026-11-24T12:19:20Z", 0) > revision("2026-11-24T12:19:19Z", 1000)
    assert revision("2026-11-24T12:19:19Z", 99999) < 2**63  # within a signed 64-bit integer
    with pytest.raises(ValueError, match="100000 deliveries"):
        revision("2026-11-24T12:19:19Z", 100000)


def test_inside_the_loader_container_local_is_the_whole_memory_the_runtime_gives_and_the_measured_worker_size_sets_the_workers(monkeypatch):
    """Inside a container the memory seen is the runtime's whole allotment (`local` elsewhere is half a machine).
    A measured worker of 0.4 GB in 3.9 GB: 9 workers."""
    monkeypatch.setattr(chain.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(chain, "physical_gb", lambda: 3.9)
    subpipelines = [{"name": "a1", "workers": 4, "worker_gb": 0.4}, {"name": "b1", "workers": 2, "worker_gb": 0.4}]
    monkeypatch.setattr(chain, "in_container", lambda: True)
    assert chain.worker_budget(subpipelines, "local") == {"workers": 9, "limit": "memory"}
    monkeypatch.setattr(chain, "in_container", lambda: False)  # on the Mac itself half of it is the load's: 1.95 GB, 4 workers
    assert chain.worker_budget(subpipelines, "local")["workers"] == 4
    assert all(subpipeline["worker_gb"] == 0.4 for subpipeline in chain.load_jobs())  # the file's default is the measured size


def test_a_lane_of_a_load_that_named_its_subpipelines_takes_only_those_and_a_load_that_named_none_takes_them_all(tmp_path, monkeypatch):
    """`--in-lanes` restarts what is left: the begin records the named subpipelines, and a lane takes no other."""
    subpipelines = [_subpipeline("a1"), _subpipeline("a2"), _subpipeline("a3"), _subpipeline("b1")]
    ran = []

    def attempt(subpipeline, env, state, share=None, give_back=False, granted=None):
        ran.append(subpipeline["name"])
        chain.note(f"{subpipeline['name']} done: Done", state)
        return True
    checked(monkeypatch, chain, "run_attempts", attempt)
    checked(monkeypatch, chain, "external_loads", lambda: set())
    state = tmp_path / "named.log"
    chain.begin_load(state, ["a2", "b1"])
    assert chain.run_lane(subpipelines, {}, state, "1") is True and ran == ["a2", "b1"]
    ran.clear()
    every = tmp_path / "every.log"
    chain.begin_load(every)
    assert chain.run_lane(subpipelines, {}, every, "1") is True and ran == ["a1", "a2", "a3", "b1"]


def test_a_subpipeline_with_one_session_waiting_on_a_lock_among_sessions_waiting_on_the_client_is_locked():
    rows = [("chain-s", "active", "Lock", "transactionid", 5, "update silver.t set a = 1"),
            ("chain-s", "idle in transaction", "Client", "ClientRead", 5, "select 1 from silver.t"),
            ("chain-s", "idle in transaction", "Client", "ClientRead", 5, "select 1 from silver.t")]
    mine = chain.summarize_sessions(rows)["s"]
    assert mine["wait"] == "Client:ClientRead" and mine["lock_waiting"] == 1  # the commonest wait is not the one that locks
    assert chain.verdict_kind(log_age=120.0, cpu=0.0, lock_waiters=3, evidence=mine) == "locked"
    assert chain.verdict_kind(log_age=120.0, cpu=0.0, lock_waiters=2, evidence=mine) == "progressing"  # one or two waiters are normal


def gate(tmp_path, want=4, free=None, running=lambda: True, sleeps=None, pressed=lambda: False, **more):
    """`admit` with a memory reading from a list (one per look), a CPU that is not pressed unless said, and a sleep that records."""
    looks = iter(free if isinstance(free, list) else [free])
    return chain.admit(want, 0.4, tmp_path / "gate", free=lambda: next(looks), running=running, pressed=pressed,
                       sleep=lambda seconds: sleeps.append(seconds) if sleeps is not None else None, settle=0, **more)


def test_a_subpipeline_takes_its_declared_workers_when_the_memory_is_there_and_as_many_as_fit_when_it_is_not(tmp_path):
    assert gate(tmp_path, free=3.0) == 4  # 7 workers fit: the subpipeline's own four
    assert gate(tmp_path, free=1.3) == 3  # three at 0.4 GB
    assert gate(tmp_path, free=0.85) == 2  # two fit at 0.4 GB, and two is half of four
    assert gate(tmp_path, free=0.3, running=lambda: False) == 2  # nothing fits and nothing else runs: the floor, not fewer
    assert gate(tmp_path, want=1, free=0.1, running=lambda: False) == 1


def test_a_subpipeline_of_one_document_waits_for_all_its_workers_since_it_can_never_be_raised_later(tmp_path):
    """The controller never moves a subpipeline of one document, so it waits for the memory of every worker it declares."""
    waited = []
    assert gate(tmp_path, free=[0.85, 1.3, 2.0], sleeps=waited, one_document=True) == 4  # 2, then 3 fit: it waits for 4
    assert waited == [chain.GATE_POLL_SECONDS] * 2
    waited.clear()
    assert gate(tmp_path, free=[0.1], running=lambda: False, sleeps=waited, one_document=True) == 4  # nothing else runs
    assert waited == []


@pytest.mark.parametrize("value", [1, 0, "yes"])
def test_one_document_is_a_boolean_in_the_load_jobs_file(value, tmp_path):
    jobs = tmp_path / "load-jobs.yaml"
    jobs.write_text(yaml.safe_dump({"capture_label": "t", "subpipelines": [{"name": "a", "one_document": value}]}))
    with pytest.raises(ValueError, match="one_document is true or false"):
        chain.load_jobs(jobs, tmp_path)


@pytest.mark.parametrize("code, text, line", [
    (0, "Done: 1 documents loaded, 0 already loaded before", "g done: Done: 1 documents loaded"),
    (1, "Load stopped: 1 of 1 did not finish", "g attempt 1 stopped rc=1"),
])
def test_a_subpipeline_writes_the_peak_memory_its_load_was_sampled_at(code, text, line, tmp_path, monkeypatch):
    """The next reload declares a subpipeline's `peak_gb` from what its last load was seen to hold."""
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "PEAK_SAMPLE_SECONDS", 0.01)
    checked(monkeypatch, chain, "wait_for", lambda subpipeline, state, poll=30, others_run=True: set())
    checked(monkeypatch, chain, "admit", lambda want, worker_gb, lock, **more: want)
    held = iter([262144, 524288, 131072])  # KB: 0.25, 0.5, then 0.125 GiB
    checked(monkeypatch, chain, "process_listing",
            lambda: f"10 1 0:01 {next(held, 0)} edgar-warehouse load --source s --target t --workers 2\n")

    def load(subpipeline, env, log):
        chain.time.sleep(0.3)
        log.write_text(text)
        return code, text

    checked(monkeypatch, chain, "run_deliveries", load)
    state = tmp_path / "state.log"
    chain.run_attempts({**_subpipeline("g", source="s", target="t"), "workers": 2, "attempts": 1}, {}, state)
    written = next(entry for entry in state.read_text().splitlines() if line in entry)
    assert written.endswith("; sampled peak 0.50 GB")


def test_a_subpipeline_declared_one_document_is_admitted_as_one(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "wait_for", lambda *a, **k: set())
    monkeypatch.setattr(chain, "admit", lambda want, gb, lock, one_document=False, **k: seen.append(one_document) or want)
    monkeypatch.setattr(chain, "run_deliveries", lambda subpipeline, env, log: (0, "Done: 1 documents loaded, 0 already loaded before"))
    state = tmp_path / "state.log"
    for declared in (True, False):
        subpipeline = {**_subpipeline("g"), "workers": 8, "attempts": 1, "source": "s", "target": "t",
                **({"one_document": True} if declared else {})}
        assert chain.run_attempts(subpipeline, {}, state)
    assert seen == [True, False]


def test_a_subpipeline_waits_for_the_peak_a_running_subpipeline_has_yet_to_reach(tmp_path):
    """Free memory now is not free while a running subpipeline is still growing to its measured peak: that share is held back."""
    waited, held = [], iter([0.7, 0.0])  # a running subpipeline declares 1.0 GB and holds 0.3 GB, then it has reached its peak
    assert chain.admit(4, 0.5, tmp_path / "gate", free=lambda: 1.5, running=lambda: True, pressed=lambda: False,
                       sleep=lambda seconds: waited.append(seconds), settle=0, reserved=lambda: next(held)) == 3
    assert waited == [chain.GATE_POLL_SECONDS]  # 1.5 GB less 0.7 held back is under the 1.0 GB of two workers


def test_a_subpipeline_with_a_measured_peak_waits_for_it_though_its_workers_need_less(tmp_path):
    waited = []
    assert gate(tmp_path, want=1, free=[0.6, 1.0], sleeps=waited, peak_gb=0.9) == 1  # one worker is 0.4 GB, its peak 0.9
    assert waited == [chain.GATE_POLL_SECONDS]


def test_the_unreached_peak_of_the_running_subpipelines_is_their_declared_peak_less_what_they_hold():
    subpipelines = [{**_subpipeline("big", source="s1"), "peak_gb": 1.0}, {**_subpipeline("plain", source="s2")},
             {**_subpipeline("idle", source="s3"), "peak_gb": 4.0}]
    listing = ("10 1 0:01 196608 edgar-warehouse load --source s1 --target mastering --workers 2\n"
               "11 10 0:01 65536 python -m worker\n"
               "20 1 0:01 512000 edgar-warehouse load --source s2 --target mastering --workers 2\n")
    assert chain.unreached_peaks(subpipelines, listing) == 0.75  # big holds 0.25 GB of its 1.0; plain declares none; idle runs not
    assert chain.unreached_peaks(subpipelines, listing, besides="big") == 0.0


@pytest.mark.parametrize("value", [0, -1.0, "1 GB", True])
def test_a_peak_is_a_positive_number_of_gigabytes(value, tmp_path):
    jobs = tmp_path / "load-jobs.yaml"
    jobs.write_text(yaml.safe_dump({"capture_label": "t", "subpipelines": [{"name": "a", "peak_gb": value}]}))
    with pytest.raises(ValueError, match="peak_gb is a positive number of gigabytes"):
        chain.load_jobs(jobs, tmp_path)


def test_a_subpipeline_waits_for_the_memory_of_its_floor_while_other_loads_run_and_starts_at_its_floor_when_none_runs(tmp_path):
    waited = []
    assert gate(tmp_path, free=[0.3, 0.5, 2.0], sleeps=waited) == 4  # 0.8 GB is the floor of two workers
    assert waited == [chain.GATE_POLL_SECONDS] * 2
    waited.clear()
    assert gate(tmp_path, free=[0.1], running=lambda: False, sleeps=waited) == 2  # nothing runs: waiting would be forever
    assert waited == []


def test_a_subpipeline_waits_while_the_cpu_is_pressed_though_the_memory_is_there_and_not_when_nothing_else_runs(tmp_path):
    waited, looks = [], iter([True, True, False])
    assert gate(tmp_path, free=[3.0, 3.0, 3.0], pressed=lambda: next(looks), sleeps=waited) == 4
    assert waited == [chain.GATE_POLL_SECONDS] * 2  # the controller would take back what a pressed machine admits
    waited.clear()
    assert gate(tmp_path, free=[3.0], pressed=lambda: True, running=lambda: False, sleeps=waited) == 4 and waited == []


def test_a_container_with_no_memory_limit_to_read_gives_the_declared_workers_without_waiting(tmp_path):
    waited = []
    assert gate(tmp_path, free=None, sleeps=waited) == 4 and waited == []


def test_the_free_memory_is_the_cgroup_limit_less_the_use_but_not_the_file_cache_and_the_machines_when_it_has_no_limit(tmp_path):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemTotal: {4 * 2**20} kB\nMemAvailable: {3 * 2**19} kB\n")  # 1.5 GB
    (tmp_path / "memory.max").write_text(str(4 * 2**30))
    (tmp_path / "memory.current").write_text(str(3 * 2**30))
    (tmp_path / "memory.stat").write_text(f"anon 1\ninactive_file {2**29}\n")
    assert chain.free_gb(tmp_path, tmp_path / "no-meminfo") == 1.5  # 4 - 3 + 0.5
    (tmp_path / "memory.max").write_text("max\n")
    assert chain.free_gb(tmp_path, meminfo) == 1.5  # no limit on the container: what the machine has available
    assert chain.free_gb(tmp_path / "missing", tmp_path / "no-meminfo") is None


def test_the_share_of_memory_free_is_the_free_memory_over_the_cgroup_limit_or_the_machines_total(tmp_path):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemTotal: {6 * 2**20} kB\nMemAvailable: {3 * 2**19} kB\n")  # 1.5 of 6 GB
    (tmp_path / "memory.max").write_text(str(4 * 2**30))
    (tmp_path / "memory.current").write_text(str(3 * 2**30))
    (tmp_path / "memory.stat").write_text(f"inactive_file {2**29}\n")
    assert chain.free_share(tmp_path, meminfo) == 0.375  # 1.5 free of a 4 GB limit
    (tmp_path / "memory.max").write_text("max\n")
    assert chain.free_share(tmp_path, meminfo) == 0.25  # no limit: 1.5 available of the machine's 6 GB
    assert chain.free_share(tmp_path / "missing", tmp_path / "no-meminfo") is None


def test_the_status_reads_the_share_of_memory_free_inside_a_linux_container(monkeypatch):
    monkeypatch.setattr(chain.sys, "platform", "linux")
    monkeypatch.setattr(chain, "free_share", lambda: 0.3)
    assert chain.machine_reading()["memory_free"] == 0.3


def test_the_next_subpipeline_is_admitted_at_once_and_reads_the_first_one_s_quota_as_taken(tmp_path):
    """The gate is released when a subpipeline is admitted: the next one comes in at once, with the memory the first one's quota holds
    taken from the free reading (3.0 GB free, the first holds 4 workers x 0.4 GB, so the second gets 3 workers, not 4)."""
    import threading
    import time as clock
    lock = tmp_path / "gate"
    assert chain.admit(4, 0.4, lock, free=lambda: 3.0, running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=60) == 4
    began, seen = clock.monotonic(), []
    second = threading.Thread(target=lambda: seen.append((chain.admit(4, 0.4, lock, free=lambda: 3.0, running=lambda: True,
                                                                      pressed=lambda: False, sleep=lambda s: None, settle=60), clock.monotonic() - began)))
    second.start()
    second.join(5)
    assert seen and seen[0][0] == 3 and seen[0][1] < 0.5


def test_a_reservation_is_released_once_its_hold_has_passed(tmp_path):
    import time as clock
    lock = tmp_path / "gate"
    assert chain.admit(4, 0.4, lock, free=lambda: 3.0, running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=0.2) == 4
    assert chain.admit(4, 0.4, lock, free=lambda: 3.0, running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=0.2) == 3
    clock.sleep(0.3)
    assert chain.admit(4, 0.4, lock, free=lambda: 3.0, running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=0.2) == 4
def test_a_subpipeline_waiting_for_memory_lets_a_subpipeline_that_fits_be_admitted_meanwhile(tmp_path):
    """A subpipeline waiting for all its workers' memory never holds the gate while it waits: subpipelines of other lanes that fit start."""
    lock, room, admitted, waiting = tmp_path / "gate", [1.0], [], threading.Event()

    def wait(seconds):
        waiting.set()
        chain.time.sleep(0.01)

    big = threading.Thread(target=lambda: admitted.append(("big", chain.admit(
        8, 0.4, lock, free=lambda: room[0], running=lambda: True, pressed=lambda: False, sleep=wait, settle=0,
        one_document=True))), daemon=True)
    big.start()
    assert waiting.wait(5)  # the big subpipeline waits for 3.2 GB
    assert chain.admitting(lock)  # the controller raises nothing while a subpipeline waits for memory
    small = threading.Thread(target=lambda: admitted.append(("small", chain.admit(
        1, 0.4, lock, free=lambda: room[0], running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=0))),
        daemon=True)
    small.start()
    small.join(5)
    assert admitted == [("small", 1)]  # admitted while the big subpipeline still waits
    room[0] = 4.0
    big.join(5)
    assert admitted == [("small", 1), ("big", 8)]


@pytest.mark.parametrize("failing", ["running", "say"])
def test_a_waiter_that_fails_lets_go_of_the_gate_and_its_mark(failing, tmp_path):
    def broken(*args):
        raise OSError("unreadable")
    kinds = {"running": broken if failing == "running" else (lambda: True), "say": broken if failing == "say" else (lambda text: None)}
    with pytest.raises(OSError):
        chain.admit(8, 0.4, tmp_path / "gate", free=lambda: 1.0, running=kinds["running"], pressed=lambda: False,
                    sleep=lambda s: None, settle=3600, say=kinds["say"], one_document=True)
    assert not chain.admitting(tmp_path / "gate")


def test_a_lower_priority_subpipeline_waits_while_an_urgent_subpipeline_waits_on_the_store(tmp_path):
    """A priority 2 or 3 subpipeline with store workers to spare still waits while a priority 1 subpipeline waits for the store, so
    the store's workers go to the urgent subpipeline first. It starts once the urgent subpipeline is admitted."""
    lock, ahead, waits = tmp_path / "gate", threading.Event(), []
    ahead.set()

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) == 2:
            ahead.clear()

    granted = chain.admit(4, 0.4, lock, free=lambda: 9.0, running=lambda: True, pressed=lambda: False, sleep=sleep,
                          settle=0, store=lambda: 8, ahead=ahead.is_set)
    assert granted == 4 and len(waits) == 2


def test_an_urgent_subpipeline_waiting_on_the_store_is_marked_until_it_is_admitted(tmp_path):
    lock, store, seen = tmp_path / "gate", [0], []

    def sleep(seconds):
        seen.append(chain.urgent_waiting(lock))
        store[0] = 8

    granted = chain.admit(4, 0.4, lock, free=lambda: 9.0, running=lambda: True, pressed=lambda: False, sleep=sleep,
                          settle=0, store=lambda: store[0], urgent=True)
    assert granted == 4 and seen == [True]
    assert not chain.urgent_waiting(lock)


def test_a_read_that_fails_while_a_subpipeline_waits_does_not_keep_the_lock(tmp_path):
    def broken():
        raise OSError("unreadable")
    with pytest.raises(OSError):
        chain.admit(4, 0.4, tmp_path / "gate", free=broken, running=lambda: True, pressed=lambda: False, sleep=lambda s: None, settle=3600)
    assert gate(tmp_path, free=3.0) == 4  # the lock is free again


def test_a_subpipeline_says_once_that_it_waits_for_memory(tmp_path):
    said = []
    gate(tmp_path, free=[0.1, 0.1, 2.0], say=said.append)
    assert len(said) == 1 and said[0].startswith("waits for 0.8 GB of free memory (0.1 GB now)")


def test_a_load_of_another_lane_is_seen_by_its_command_line_in_either_form_the_loader_runs_it(monkeypatch):
    def listing(text):
        monkeypatch.setattr(chain.subprocess, "run", lambda *a, **k: type("Out", (), {"stdout": text})())
        return chain.load_running()

    assert listing("/sbin/init\nedgar-warehouse load --source a --target b --workers 2\n")
    assert listing("python -c from edgar_warehouse.cli import main; sys.exit(main()) load --source a --target b --workers 2\n")
    assert not listing("/sbin/init\npytest -k load\nedgar-warehouse silver links\n")


NOW = chain.datetime(2026, 11, 25, 16, 0, tzinfo=chain.ZoneInfo("America/New_York"))


def _engine(monkeypatch, tmp_path, body):
    """The load as a real process: `body` (one line of Python) sees its own argument list and the folder it may write in."""
    monkeypatch.setattr(chain, "ENGINE", [sys.executable, "-c", f"import os, subprocess, sys, time; folder = {str(tmp_path)!r}; exec({body!r})"])
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "ROOT", tmp_path)
    checked(monkeypatch, chain, "admit", lambda want, worker_gb, lock, say, **more: want)
    return {**_subpipeline("a1"), "attempts": 1, "workers": 8, "bundles": 1, "deliveries": [{"delivery": "d", "capture": "c", "capture_run": "r"}]}


# The first load starts a worker process and works on; the next one, with other workers, finishes.
WORKS_THEN_FINISHES = """
count = sys.argv[sys.argv.index('--workers') + 1]
open(folder + '/counts', 'a').write(count + ' ')
if count == '8':
    worker = subprocess.Popen(['sleep', '300'])
    open(folder + '/pids', 'w').write(f'{os.getpid()} {worker.pid}')
    time.sleep(300)
print('Done: 1 documents loaded, 0 already loaded before')
"""


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return "Z" not in subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout


def test_a_running_subpipeline_asked_to_move_ends_its_load_and_its_workers_and_goes_on_in_the_same_attempt(monkeypatch, tmp_path):
    subpipeline, state = _engine(monkeypatch, tmp_path, WORKS_THEN_FINISHES), tmp_path / "state.log"
    os.mkfifo(tmp_path / "pids")  # a read of it ends when the load has written it
    ended = []
    lane = threading.Thread(target=lambda: ended.append(chain.run_attempts(subpipeline, dict(os.environ), state, others_run=False)), daemon=True)
    lane.start()
    driver, worker = map(int, (tmp_path / "pids").read_text().split())
    listing = (f"{driver} 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 8\n"
               f"{worker} {driver} 0:01 100 sleep 300\n")
    checked(monkeypatch, chain, "process_listing", lambda: listing)
    assert chain.ask_move(subpipeline, 4, state)
    lane.join()
    assert ended == [True]  # its one attempt is not used up by the move
    assert (tmp_path / "counts").read_text().split() == ["8", "4"]
    assert not _alive(driver) and not _alive(worker)
    assert not chain.move_path(state, "a1").exists()


# The first load reports its first bundle and works on; the one after the move finds it loaded and loads the second.
LOADS_A_BUNDLE_THEN_IS_MOVED = """
count = sys.argv[sys.argv.index('--workers') + 1]
if count == '8':
    print('Bundle 1/2: 512 of 512 documents to load', flush=True)
    worker = subprocess.Popen(['sleep', '300'])
    open(folder + '/pids', 'w').write(f'{os.getpid()} {worker.pid}')
    time.sleep(300)
print('Bundle 1/2: all 512 documents already loaded')
print('Bundle 2/2: 92 of 92 documents to load')
print('Done: 92 documents loaded, 512 already loaded before')
"""


def test_a_moved_subpipelines_done_line_counts_what_every_process_of_the_attempt_loaded(monkeypatch, tmp_path):
    """A moved subpipeline's done line counts every process of the attempt, not only the last one."""
    subpipeline, state = _engine(monkeypatch, tmp_path, LOADS_A_BUNDLE_THEN_IS_MOVED), tmp_path / "state.log"
    os.mkfifo(tmp_path / "pids")
    ended = []
    lane = threading.Thread(target=lambda: ended.append(chain.run_attempts(subpipeline, dict(os.environ), state, others_run=False)), daemon=True)
    lane.start()
    driver, worker = map(int, (tmp_path / "pids").read_text().split())
    listing = (f"{driver} 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 8\n"
               f"{worker} {driver} 0:01 100 sleep 300\n")
    checked(monkeypatch, chain, "process_listing", lambda: listing)
    assert chain.ask_move(subpipeline, 4, state)
    lane.join()
    assert ended == [True]
    assert "a1 done: Done: 604 documents loaded, 0 already loaded before, over 2 processes (moved)" in state.read_text()
    moved_log = chain.LOGS / f"chain-{chain.RUN}-a1.log.attempt-1.move-1"
    assert "Bundle 1/2: 512 of 512 documents to load" in moved_log.read_text()


@pytest.mark.parametrize("moved, last, done", [
    ([], "Bundle 1/1: 3 of 5 documents to load\nDone: 3 documents loaded, 2 already loaded before",
     "Done: 3 documents loaded, 2 already loaded before"),
    (["Bundle 1/2: 3 of 5 documents to load\n"],
     "Bundle 1/2: all 5 documents already loaded\nBundle 2/2: 4 of 4 documents to load\nDone: 4 documents loaded, 5 already loaded before",
     "Done: 7 documents loaded, 2 already loaded before, over 2 processes (moved)"),
    (["Input 1/2: d1\nBundle 1/1: 5 of 5 documents to load\n"],
     "Input 1/2: d1\nBundle 1/1: all 5 documents already loaded\nDone: 0 documents loaded, 5 already loaded before\n"
     "Input 2/2: d2\nBundle 1/1: 6 of 6 documents to load\nDone: 6 documents loaded, 0 already loaded before",
     "Done: 11 documents loaded, 0 already loaded before, in 2 deliveries, over 2 processes (moved)"),
    (["it was stopped before it named a bundle\n"], "Done: 9 documents loaded, 0 already loaded before",
     "Done: 9 documents loaded, 0 already loaded before"),
])
def test_each_bundle_counts_as_its_first_report_in_the_attempt_says(moved, last, done):
    assert chain.attempt_done_line(moved, last) == done


def test_a_load_that_fails_by_itself_is_a_failed_attempt_though_a_move_was_asked_meanwhile(monkeypatch, tmp_path):
    state = tmp_path / "state.log"
    subpipeline = _engine(monkeypatch, tmp_path, "open(folder + '/state.log.move-a1', 'w').write('4'); print('SomeError: broken'); sys.exit(1)")
    assert not chain.run_attempts(subpipeline, dict(os.environ), state, others_run=False)
    assert "a1 attempt 1 stopped rc=1" in state.read_text()
    assert not chain.move_path(state, "a1").exists()


def test_a_load_ended_by_a_signal_nobody_asked_for_is_a_failed_attempt_and_a_request_left_before_is_not_its_own(monkeypatch, tmp_path):
    state = tmp_path / "state.log"
    chain.move_path(state, "a1").write_text("4")
    subpipeline = _engine(monkeypatch, tmp_path, "os.kill(os.getpid(), 15); time.sleep(30)")
    assert not chain.run_attempts(subpipeline, dict(os.environ), state, others_run=False)
    assert "a1 attempt 1 stopped rc=-15" in state.read_text()


def test_a_load_that_has_ended_is_asked_nothing(monkeypatch, tmp_path):
    checked(monkeypatch, chain, "process_listing", lambda: "")
    assert not chain.ask_move(_subpipeline("a1"), 4, tmp_path / "state.log")
    assert list(tmp_path.iterdir()) == []


def test_a_raise_is_held_to_the_workers_the_free_memory_carries_with_a_share_left_over():
    assert chain.headroom(2, (1, 9), 1.3, 0.4) == (1, 4)  # 0.8 GB above the share left over: two more
    assert chain.headroom(2, (1, 3), 9.0, 0.4) == (1, 3)  # never above the capacity
    assert chain.headroom(4, (1, 9), 0.2, 0.4) == (1, 4)  # none spare: no raise, and it can still fall
    assert chain.headroom(4, (1, 9), None, 0.4) == (1, 4)  # unread: no raise


def test_a_subpipeline_is_settled_from_the_last_start_its_state_file_names():
    text = ("11-25 09:00:00 ET a1 attempt 1 start\n11-25 15:30:00 ET controller moves a1 from 2 to 4 workers\n"
            "11-25 15:31:00 ET a1 attempt 1 start with 4 of its 8 workers\n")
    assert chain.last_starts(text, 2026) == {"a1": NOW.replace(hour=15, minute=31)}


def _following(monkeypatch, tmp_path, limits, free=2.5, counts=(2, 2), one_document=(), log=None):
    """Two lanes' subpipelines running under the stated `limits`; returns the state file, the moves asked, and a cycle that sees one
    more bundle completed than the cycle before."""
    subpipelines = [{**_subpipeline(name, lane), "workers": 2, "worker_gb": 0.4, **({"one_document": True} if name in one_document else {})}
             for name, lane in (("first", "A"), ("second", "B"))]
    state, asked, done = tmp_path / "state.log", [], [0]
    state.write_text("".join(f"11-25 15:00:00 ET {s['name']} attempt 1 start\n" for s in subpipelines))
    listing = "".join(f"{i} 1 0:01 100 edgar-warehouse load --source {s['source']} --target mastering --workers {n}\n"
                      for i, (s, n) in enumerate(zip(subpipelines, counts), 10))
    source = tmp_path / "limits.json"
    source.write_text(json.dumps(limits))
    checked(monkeypatch, chain, "process_listing", lambda: listing)
    checked(monkeypatch, chain, "subpipeline_log_text", log or (lambda name: "".join(
        f"Bundle {n}/9:\n  run r{n} complete in 1 s\n" for n in range(1, done[0] + 1)) or "Bundle 1/9:\n"))
    checked(monkeypatch, chain, "free_gb", lambda root=None, meminfo=None: free)
    checked(monkeypatch, chain, "database_load", lambda reader_url: None)
    checked(monkeypatch, chain, "clock", lambda: NOW)
    checked(monkeypatch, chain, "ask_move", lambda subpipeline, count, state: asked.append((subpipeline["name"], count)) or True)
    memory = chain.Memory()

    def cycle():
        chain.control_cycle(subpipelines, state, memory, source=str(source))
        done[0] += 1

    return state, asked, cycle


def test_a_subpipeline_is_moved_to_the_workers_stated_for_it_once_a_bundle_completes(monkeypatch, tmp_path):
    state, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"second": 4}})
    cycle()
    assert asked == []  # the first look names no completion: a bundle may be in flight
    cycle()
    assert asked == [("second", 4)]
    text = state.read_text()
    assert "controller moves second from 2 to 4 workers (stated limit)" in text
    assert "limits applied: version" in text and "second 4" in text


@pytest.mark.parametrize("limits", [{}, {"store_workers": 3}, {"steps": {"first": 2, "second": 2}}])
def test_nothing_is_moved_that_no_limit_changes_whatever_the_machine_reads(monkeypatch, tmp_path, limits):
    for free in (0.05, 100.0):
        _, asked, cycle = _following(monkeypatch, tmp_path, limits, free=free)
        for _ in range(6):
            cycle()
        assert asked == []


def test_a_lower_stated_count_is_followed_with_no_memory_to_spare(monkeypatch, tmp_path):
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 1}}, free=0.05)
    cycle(), cycle()
    assert asked == [("first", 1)]


def test_a_raise_stays_inside_the_free_memory(monkeypatch, tmp_path):
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 9}}, free=1.3)  # room for two more at 0.4 GB
    cycle(), cycle()
    assert asked == [("first", 4)]
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 9}}, free=0.3)
    cycle(), cycle()
    assert asked == []


@pytest.mark.parametrize("left, asked_for", [(0, []), (-2, []), (1, [("first", 3)]), (None, [("first", 4)])])
def test_a_raise_stays_inside_what_the_store_can_still_take(monkeypatch, tmp_path, left, asked_for):
    """A moved subpipeline gives its own workers back, so it can have those and what the store has left: never a count the
    restarted subpipeline would not get, which would move it again at every bundle."""
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 4}}, free=100.0)
    checked(monkeypatch, chain, "store_left", lambda listing=None, charges=None: left)
    cycle(), cycle()
    assert asked == asked_for


@pytest.mark.parametrize("counts, charged, stated, asked_for", [
    ((2, 6), 1, 4, []),  # one session measured: its restart would get its own charge and the one left, no more than it has
    ((5, 3), 2, 8, []),
    ((8, 1), 5, 16, []),  # a count past what the store carries is held to it
    ((2, 5), 1, 4, [("first", 3)]),
    ((2, 2), 2, 4, [("first", 4)]),
])
def test_a_raise_is_asked_only_for_a_count_its_restart_would_get(monkeypatch, tmp_path, counts, charged, stated, asked_for):
    """The store carries eight. A subpipeline is charged the sessions it was measured to open, which its restart gives back."""
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": stated}}, free=100.0, counts=counts)
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    checked(monkeypatch, chain, "session_charges", lambda state, subpipelines, since, readings=2: {("first", "mastering"): charged})
    cycle(), cycle()
    assert asked == asked_for
    for name, count in asked:  # the restart is given exactly the count asked, so the next bundle moves it no further
        others = counts[1]
        assert chain.admit(count, 0.4, tmp_path / "gate", free=lambda: 100.0, running=lambda: True, pressed=lambda: False,
                           sleep=lambda s: pytest.fail("it waited"), settle=0, had=counts[0], store=lambda: 8 - others) == count


@pytest.mark.parametrize("want, had, left, free, starts", [
    (2, 4, -2, 100.0, 2),  # lowered while the store is over its limit: it starts at once with what it was lowered to
    (8, 2, 0, 100.0, 2),  # raised, and another load took the room meanwhile: it keeps what it had
    (8, 2, 3, 100.0, 3),
    (8, 2, None, 0.1, 8),  # the controller weighed the memory when it asked
])
def test_a_moved_subpipelines_restart_never_waits(tmp_path, want, had, left, free, starts):
    got = chain.admit(want, 0.4, tmp_path / "gate", free=lambda: free, running=lambda: True, pressed=lambda: True,
                      sleep=lambda s: pytest.fail("it waited"), settle=0, had=had, store=lambda: left)
    assert got == starts


@pytest.mark.parametrize("priority, more", [(1, 8), (2, 0), (3, 0)])
def test_a_priority_1_subpipeline_may_take_as_many_store_workers_again(monkeypatch, tmp_path, priority, more):
    """With the store's workers all in use, a priority 1 subpipeline still finds the store's limit again (100 percent on hosted); another finds none."""
    state, found = tmp_path / "state.log", []
    state.write_text("")
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setenv("LOAD_STORE", "hosted")
    checked(monkeypatch, chain, "load_jobs", lambda: [])
    checked(monkeypatch, chain, "wait_for", lambda subpipeline, state, others_run=True: False)
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    checked(monkeypatch, chain, "process_listing",
            lambda: "edgar-warehouse load --source other --target silver --workers 8\n")
    checked(monkeypatch, chain, "run_deliveries", lambda subpipeline, env, log: log.write_text("") or (0, "Done: 0 documents loaded"))
    monkeypatch.setattr(chain, "admit", lambda want, gb, lock, **kwargs: found.append(kwargs["store"]()) or want)
    assert chain.run_attempts({**_subpipeline("first"), "workers": 8, "priority": priority, "attempts": 1}, {}, state) is True
    assert found == [more]


def test_a_one_document_priority_1_subpipeline_starts_with_all_its_workers_while_one_of_the_extra_ones_is_free(monkeypatch, tmp_path):
    """11 workers in use where the store's limit is 8: one of the 16 is free, and the subpipeline starts with all 8 of its own."""
    state, started, admit = tmp_path / "state.log", [], chain.admit
    state.write_text("")
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setenv("LOAD_STORE", "hosted")
    checked(monkeypatch, chain, "load_jobs", lambda: [])
    checked(monkeypatch, chain, "wait_for", lambda subpipeline, state, others_run=True: False)
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    checked(monkeypatch, chain, "process_listing",
            lambda: "edgar-warehouse load --source other --target silver --workers 11\n")
    monkeypatch.setattr(chain, "admit", lambda want, gb, lock, **kwargs: admit(want, gb, lock, **{
        **kwargs, "free": lambda: 100.0, "running": lambda: True, "pressed": lambda: False, "settle": 0,
        "sleep": lambda seconds: pytest.fail("it waited")}))
    checked(monkeypatch, chain, "run_deliveries",
            lambda subpipeline, env, log: started.append(subpipeline["workers"]) or log.write_text("") or (0, "Done: 0 documents loaded"))
    subpipeline = {**_subpipeline("first"), "workers": 8, "priority": 1, "one_document": True, "attempts": 1}
    assert chain.run_attempts(subpipeline, {}, state) is True
    assert started == [8]


def test_a_restart_is_told_what_the_subpipeline_had_and_a_stated_count_never_passes_the_stores(monkeypatch, tmp_path):
    state, asked, ends = tmp_path / "state.log", [], [(-15, ""), (0, "Done: 0 documents loaded")]
    state.write_text("")
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    checked(monkeypatch, chain, "load_jobs", lambda: [])
    checked(monkeypatch, chain, "wait_for", lambda subpipeline, state, others_run=True: False)
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    checked(monkeypatch, chain, "take_move", lambda state, name: 6 if len(ends) == 1 and len(asked) == 1 else None)

    def admit(want, worker_gb, lock, **kwargs):
        asked.append((want, kwargs["had"]))
        return want

    def deliveries(subpipeline, env, log):
        log.write_text("")
        return ends.pop(0)

    monkeypatch.setattr(chain, "admit", admit)
    checked(monkeypatch, chain, "run_deliveries", deliveries)
    chain.load_limits.keep(state, {"steps": {"first": 40}})
    assert chain.run_attempts({**_subpipeline("first"), "workers": 2, "attempts": 1}, {}, state) is True
    assert asked == [(8, None), (6, 8)]


def test_a_subpipeline_waiting_on_a_drained_subpipeline_is_no_failure(monkeypatch, tmp_path):
    state = tmp_path / "state.log"
    subpipelines = [{**_subpipeline("a1"), "attempts": 1}, {**_subpipeline("b1", waits=["a1"]), "attempts": 1}]
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    chain.begin_load(state)
    chain.load_limits.keep(state, {"drain": True})
    for lane in ("1", "2"):
        assert chain.run_lane(subpipelines, {}, state, lane) is False
        chain.mark_lane_stopped(subpipelines, state, lane)
    stopped = [line.split(" ET ")[1] for line in state.read_text().splitlines() if " stopped:" in line]
    assert stopped == [f"{name} stopped: not started, the load is draining" for name in ("a1", "b1")]


def test_every_subpipeline_a_drain_leaves_unstarted_says_so_and_nothing_calls_it_a_failure(monkeypatch, tmp_path):
    state, subpipelines = tmp_path / "state.log", [{**_subpipeline(name), "attempts": 1} for name in ("a1", "a2", "a3")]
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    chain.begin_load(state)
    chain.load_limits.keep(state, {"drain": True})
    assert chain.run_lane(subpipelines, {}, state, "1") is False
    chain.mark_lane_stopped(subpipelines, state, "1")  # the lane's process ends without success
    stopped = [line.split(" ET ")[1] for line in state.read_text().splitlines() if " stopped:" in line]
    assert stopped == [f"{name} stopped: not started, the load is draining" for name in ("a1", "a2", "a3")]


def test_limits_that_were_never_read_are_said_once_and_a_later_reading_is_applied(monkeypatch, tmp_path):
    state, source, memory = tmp_path / "state.log", tmp_path / "limits.json", chain.Memory()
    state.write_text("")
    for _ in range(3):
        assert chain.apply_limits(str(source), [], state, memory) == {}
    assert state.read_text().count("limits cannot be read") == 1
    source.write_text('{"store_workers": 9}')
    assert chain.apply_limits(str(source), [], state, memory) == {"store_workers": 9}


def test_nothing_is_raised_while_a_subpipeline_is_being_admitted(monkeypatch, tmp_path):
    state, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 4}})
    with chain.gate_path(state).open("a") as held:
        chain.fcntl.flock(held, chain.fcntl.LOCK_EX)
        cycle(), cycle()
        assert asked == []
    cycle()
    assert asked == [("first", 4)]


def test_a_subpipeline_of_one_document_or_one_bundle_is_never_moved(monkeypatch, tmp_path):
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 4}}, one_document={"first"})
    for _ in range(4):
        cycle()
    assert asked == []
    _, asked, cycle = _following(monkeypatch, tmp_path, {"steps": {"first": 4}}, log=lambda name: "Bundle 1/1:\n")
    for _ in range(4):
        cycle()
    assert asked == []


def test_a_refused_or_unreadable_value_keeps_the_last_limits_and_each_new_version_is_said_once(tmp_path):
    state, source, memory = tmp_path / "state.log", tmp_path / "limits.json", chain.Memory()
    subpipelines = [_subpipeline("first")]
    state.write_text("")
    source.write_text('{"store_workers": 5}')
    assert chain.apply_limits(str(source), subpipelines, state, memory) == {"store_workers": 5}
    assert chain.apply_limits(str(source), subpipelines, state, memory) == {"store_workers": 5}
    source.write_text('{"store_workers": 0}')
    assert chain.apply_limits(str(source), subpipelines, state, memory) == {"store_workers": 5}
    source.unlink()
    assert chain.apply_limits(str(source), subpipelines, state, memory) == {"store_workers": 5}
    said = [line.split(" ET ", 1)[1] for line in state.read_text().splitlines()]
    assert len(said) == 2 and said[0].startswith("limits applied: version") and said[0].endswith("store 5")
    assert "limits refused" in said[1] and "store_workers is not a positive whole number" in said[1]


def test_limits_read_before_the_load_begins_are_kept_and_said_once_it_has(tmp_path):
    state, source, memory = tmp_path / "logs" / "state.log", tmp_path / "limits.json", chain.Memory()
    source.write_text('{"paused_lanes": ["1"]}')
    assert chain.apply_limits(str(source), [_subpipeline("first")], state, memory) == {"paused_lanes": ["1"]}
    assert not state.exists()
    state.write_text("")
    chain.apply_limits(str(source), [_subpipeline("first")], state, memory)
    assert "paused lanes 1" in state.read_text()


def test_the_stated_store_limit_stands_in_place_of_the_rule(tmp_path, monkeypatch):
    (tmp_path / "jobs.yaml").write_text("stores:\n  s: {vcpu: 2, memory_gb: 8, work_mem_gb: 0.375}\n")
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "RUN", "r")
    assert chain.store_workers(tmp_path / "jobs.yaml", "s") == 8
    chain.load_limits.keep(tmp_path / "chain-r.log", {"store_workers": 12})
    assert chain.store_workers(tmp_path / "jobs.yaml", "s") == 12


def test_a_paused_lanes_subpipeline_waits_until_it_is_resumed_and_a_drain_stops_it_unstarted(tmp_path):
    state, subpipeline = tmp_path / "state.log", {**_subpipeline("first"), "lane": "1"}
    state.write_text("")
    chain.load_limits.keep(state, {"paused_lanes": ["1"]})
    assert chain.may_start(subpipeline, state, sleep=lambda s: chain.load_limits.keep(state, {}), poll=0) is True
    assert "first waits: lane 1 is paused" in state.read_text()
    chain.load_limits.keep(state, {"drain": True})
    assert chain.may_start(subpipeline, state, sleep=lambda s: pytest.fail("it waited"), poll=0) is False
    assert "first stopped: not started, the load is draining" in state.read_text()
    assert chain.may_start(_subpipeline("other"), state) is False  # a drain holds every lane


def test_a_subpipeline_waiting_for_room_is_let_go_when_it_is_held_back(tmp_path):
    held = iter([False, True])
    got = chain.admit(8, 0.4, tmp_path / "gate", free=lambda: 100.0, running=lambda: True, pressed=lambda: False,
                      sleep=lambda s: None, settle=0, store=lambda: 0, held_back=lambda: next(held))
    assert got == 0


def test_a_subpipeline_starts_with_the_workers_stated_for_it_and_a_drained_load_starts_none(monkeypatch, tmp_path):
    state, asked = tmp_path / "state.log", []
    state.write_text("")
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    monkeypatch.setattr(chain, "STORES", tmp_path)
    checked(monkeypatch, chain, "load_jobs", lambda: [])
    checked(monkeypatch, chain, "wait_for", lambda subpipeline, state, others_run=True: False)

    def admit(want, worker_gb, lock, **kwargs):
        asked.append(want)
        return want

    monkeypatch.setattr(chain, "admit", admit)
    checked(monkeypatch, chain, "run_deliveries", lambda subpipeline, env, log: (0, "Done: 0 documents loaded"))
    chain.load_limits.keep(state, {"steps": {"first": 5}})
    subpipeline = {**_subpipeline("first"), "workers": 2, "attempts": 1}
    assert chain.run_attempts(subpipeline, {}, state) is True
    assert asked == [5] and "first attempt 1 start with 5 of its 5 workers" in state.read_text()
    chain.load_limits.keep(state, {"drain": True})
    assert chain.run_attempts({**subpipeline, "name": "second"}, {}, state) is False
    assert asked == [5] and "second stopped: not started, the load is draining" in state.read_text()


def test_a_controller_cycle_that_breaks_names_its_kind_only_and_the_next_goes_on(monkeypatch, tmp_path, capsys):
    cycles = []

    def broken(subpipelines, state, memory, reader_url=None, source=None):
        cycles.append(1)
        raise RuntimeError("postgresql://address")

    def sleep(_):
        if len(cycles) == 2:
            raise _Ended()

    checked(monkeypatch, chain, "load_jobs", lambda: [])
    checked(monkeypatch, chain, "control_cycle", broken)
    monkeypatch.setattr(chain.time, "sleep", sleep)
    with pytest.raises(_Ended):
        chain.control()
    said = capsys.readouterr().out
    assert said.count("RuntimeError") == 2 and "postgresql" not in said


def test_the_driver_of_a_load_is_found_though_a_worker_has_a_lower_pid_and_a_plan_is_no_load():
    plan = "7 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 2 --plan"
    listing = f"{plan}\n5 90 0:01 100 worker\n90 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 8\n"
    assert chain.load_driver(listing, "a1", "mastering") == (90, 8)
    assert chain.load_driver(plan, "a1", "mastering") is None


def test_the_driver_is_ended_before_the_workers_it_started(monkeypatch, tmp_path):
    listing = "5 90 0:01 100 worker\n90 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 8\n"
    checked(monkeypatch, chain, "process_listing", lambda: listing)
    ended = []
    checked(monkeypatch, chain.os, "kill", lambda pid, signal, /: ended.append(pid))
    assert chain.ask_move(_subpipeline("a1"), 4, tmp_path / "state.log")
    assert ended == [90, 5]


def test_a_load_that_ends_as_it_is_asked_leaves_no_request(monkeypatch, tmp_path):
    def gone(pid, signal, /):
        raise ProcessLookupError

    checked(monkeypatch, chain, "process_listing", lambda: "90 1 0:01 100 edgar-warehouse load --source a1 --target mastering --workers 8\n")
    checked(monkeypatch, chain.os, "kill", gone)
    assert not chain.ask_move(_subpipeline("a1"), 4, tmp_path / "state.log")
    assert list(tmp_path.iterdir()) == []


def test_a_load_is_complete_once_chain_done_follows_its_last_load_begins():
    assert chain.load_complete("11-25 21:08:23 ET load begins\n11-26 05:07:00 ET links rc=0\n11-26 05:07:00 ET chain done\n")
    assert not chain.load_complete("11-25 21:08:23 ET load begins\n11-26 05:07:00 ET chain done\n11-26 05:14:37 ET load begins\n")
    assert not chain.load_complete("11-25 21:08:23 ET load begins\n11-25 21:08:26 ET a attempt 1 start\n")
    assert not chain.load_complete("")


def test_a_catalog_command_cut_off_at_its_timeout_is_reaped(monkeypatch):
    """The killed command leaves no zombie of the scheduler: it is waited on, not only killed."""
    started = []
    real = chain.subprocess.Popen

    def popen(*args, **kwargs):
        started.append(real(*args, **kwargs))
        return started[-1]

    monkeypatch.setattr(chain.subprocess, "Popen", popen)
    assert chain.run_catalog_status([sys.executable, "-c", "import time; time.sleep(30)"], {**os.environ}, timeout=1) == \
        ("", "the command did not answer in time")
    assert started[0].returncode is not None  # waited on: no zombie left behind


@pytest.mark.parametrize("named, carries", [
    ("xl", 16),     # STANDARD_XL: four to a core
    ("m", 4),       # STANDARD_M: four to its one core
    ("wide", 10),   # memory-bound: half of 8 GB in 384 MB shares
    ("", None),     # a load that names no store has no store bound
])
def test_the_store_carries_four_workers_a_core_and_half_its_memory_in_work_mem_shares(tmp_path, monkeypatch, named, carries):
    (tmp_path / "jobs.yaml").write_text("stores:\n  xl: {vcpu: 4, memory_gb: 16, work_mem_gb: 0.375}\n"
                                        "  m: {vcpu: 1, memory_gb: 4, work_mem_gb: 0.375}\n"
                                        "  wide: {vcpu: 8, memory_gb: 8, work_mem_gb: 0.375}\n")
    monkeypatch.setenv("LOAD_STORE", named)
    assert chain.store_workers(tmp_path / "jobs.yaml") == carries


def test_the_workers_in_use_are_every_running_loads_own_count_once_and_a_plan_holds_none():
    listing = ("uv run --no-sync edgar-warehouse load --source a --target mastering --workers 8\n"
               "/x/.venv/bin/python /x/.venv/bin/edgar-warehouse load --source a --target mastering --workers 8\n"
               "edgar-warehouse load --source b --target silver --workers 2\n"
               "edgar-warehouse load --source c --target mastering --workers 4 --plan\n"
               "python something --workers 9\n")
    assert chain.workers_in_use(listing) == 10


def test_a_running_load_is_charged_the_sessions_it_was_measured_to_open_once_read_twice_else_its_declared_workers():
    listing = ("edgar-warehouse load --source gleif --target mastering --workers 8\n"
               "edgar-warehouse load --source sec.ownership --target silver --workers 2\n")
    assert chain.workers_in_use(listing) == 10
    assert chain.workers_in_use(listing, {("gleif", "mastering"): 2}) == 4  # 8 declared, 2 sessions opened at most
    assert chain.workers_in_use(listing, {("gleif", "mastering"): 2, ("other", "silver"): 5}) == 4  # a load not running holds none


def test_the_controller_keeps_each_running_subpipelines_peak_sessions_in_its_start_and_a_new_start_is_measured_again(tmp_path):
    state = tmp_path / "chain-r.log"
    subpipelines = [{"name": "gleif", "source": "gleif", "target": "mastering"}, {"name": "o", "source": "sec.ownership", "target": "silver"}]
    first = {"gleif": datetime(2026, 11, 27, 18, 9, 49), "o": datetime(2026, 11, 27, 18, 6, 18)}
    chain.record_sessions(state, first, {"gleif": 2, "o": 1})
    assert chain.session_charges(state, subpipelines, first) == {}  # one reading: admission keeps the declared workers
    assert chain.session_charges(state, subpipelines, first, readings=1) == {("gleif", "mastering"): 2, ("sec.ownership", "silver"): 1}
    chain.record_sessions(state, first, {"gleif": 1})
    assert chain.session_charges(state, subpipelines, first) == {("gleif", "mastering"): 2, ("sec.ownership", "silver"): 1}  # each its peak
    moved = {**first, "gleif": datetime(2026, 11, 27, 18, 30)}
    assert chain.session_charges(state, subpipelines, moved, readings=1) == {("sec.ownership", "silver"): 1}  # the old start's peak: no measure
    chain.record_sessions(state, moved, {"gleif": 0})
    assert chain.session_charges(state, subpipelines, moved, readings=1) == {("gleif", "mastering"): 0, ("sec.ownership", "silver"): 1}
    assert chain.session_charges(tmp_path / "none.log", subpipelines, first) == {}  # nothing recorded: nothing measured


def test_a_sessions_reading_that_fails_keeps_the_peaks_and_counts_no_reading(tmp_path, monkeypatch):
    state = tmp_path / "chain-r.log"
    subpipelines = [{"name": "gleif", "source": "gleif", "target": "mastering"}]
    since = {"gleif": datetime(2026, 11, 27, 18, 9, 49)}
    readings = iter([{"gleif": {"active": 1, "idle_in_transaction": 1}}, None])
    checked(monkeypatch, chain, "subpipeline_sessions", lambda reader_url: next(readings))
    chain.measure_store(state, "postgresql://x/y", since)
    chain.measure_store(state, "postgresql://x/y", since)  # unreadable
    assert chain.session_charges(state, subpipelines, since, readings=1) == {("gleif", "mastering"): 2}
    assert chain.session_charges(state, subpipelines, since) == {}  # still one reading


def test_a_one_document_subpipeline_starts_with_all_its_workers_once_the_store_has_one_free(tmp_path):
    """`gleif` (one document, 8 workers) waited 21 minutes for all 8 of the store's workers while smaller subpipelines took each one
    as it freed; it starts with one free, past the store's limit if it must."""
    got = chain.admit(8, 0.4, tmp_path / "gate", free=lambda: 100.0, running=lambda: True, pressed=lambda: False,
                      sleep=lambda s: pytest.fail("it waited"), settle=0, one_document=True, store=lambda: 1)
    assert got == 8


def test_a_subpipeline_waits_while_the_store_is_full_and_starts_with_no_more_than_it_has_left(tmp_path):
    """A client with memory to spare still waits for the store, and takes no more than the store has left."""
    left, said = iter([1, 6]), []
    got = chain.admit(8, 0.4, tmp_path / "gate", free=lambda: 100.0, running=lambda: True, pressed=lambda: False,
                      sleep=lambda s: None, settle=0, say=said.append, store=lambda: next(left))
    assert got == 6  # it waited for its floor (half of its 8), then took the 6 the store had left, not its 8
    assert said == ["waits for the store: it takes 1 more workers, 4 needed"]


def test_the_worker_budget_names_the_store_when_the_database_carries_fewer_workers_than_the_compute(monkeypatch):
    checked(monkeypatch, chain, "store_workers", lambda path=None: 4)
    subpipelines = [{"workers": 2}, {"workers": 2}, {"workers": 2}]
    assert chain.worker_budget(subpipelines, "local") == {"workers": 4, "limit": "store"}


def test_with_no_other_load_running_a_subpipeline_starts_at_its_floor_though_the_store_is_full(tmp_path):
    got = chain.admit(8, 0.4, tmp_path / "gate", free=lambda: 100.0, running=lambda: False, pressed=lambda: False,
                      sleep=lambda s: pytest.fail("it waited"), settle=0, store=lambda: 0)
    assert got == 4


def test_the_store_line_gives_the_workers_in_use_the_rows_a_minute_and_the_lock_waiters_every_ten_minutes(monkeypatch):
    monkeypatch.setenv("LOAD_STORE", "hosted")
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    readings = iter([{"mdm": 1_000, "silver": 5_000}, {"mdm": 61_000, "silver": 5_000}])
    memory = chain.Memory()
    read = lambda url: next(readings)
    assert chain.store_note(memory, "postgresql://x/y", 8, 0, now=0.0, read=read) is None  # the first reading opens a window
    assert chain.store_note(memory, "postgresql://x/y", 8, 0, now=300.0, read=read) is None  # not ten minutes yet: nothing read
    assert chain.store_note(memory, "postgresql://x/y", 8, 1, now=600.0, read=read) == (
        "store hosted: 8 of 8 workers in use; rows written a minute: mdm 6,000; 1 waiting on locks")


def test_a_store_that_could_not_be_read_writes_no_line_and_keeps_its_window_open_from_the_last_reading(monkeypatch):
    monkeypatch.setenv("LOAD_STORE", "hosted")
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    readings = iter([{"mdm": 1_000}, {}, {"mdm": 121_000}])
    memory = chain.Memory()
    read = lambda url: next(readings)
    assert chain.store_note(memory, "postgresql://x/y", 8, 0, now=0.0, read=read) is None
    assert chain.store_note(memory, "postgresql://x/y", 8, 0, now=600.0, read=read) is None  # unreadable: never "none" written
    assert chain.store_note(memory, "postgresql://x/y", 8, 0, now=1200.0, read=read) == (
        "store hosted: 8 of 8 workers in use; rows written a minute: mdm 6,000; 0 waiting on locks")


def test_a_lock_count_that_could_not_be_read_is_said_unknown_never_zero(monkeypatch):
    monkeypatch.setenv("LOAD_STORE", "hosted")
    checked(monkeypatch, chain, "store_workers", lambda path=None, name=None: 8)
    readings = iter([{"mdm": 0}, {"mdm": 60_000}])
    memory = chain.Memory()
    read = lambda url: next(readings)
    chain.store_note(memory, "postgresql://x/y", 8, None, now=0.0, read=read)
    assert chain.store_note(memory, "postgresql://x/y", 8, None, now=600.0, read=read).endswith("; lock waiters unknown")


def test_a_load_that_names_no_store_writes_no_store_line(monkeypatch):
    monkeypatch.delenv("LOAD_STORE", raising=False)
    assert chain.store_note(chain.Memory(), "postgresql://x/y", 4, 0, now=0.0, read=lambda url: pytest.fail("read")) is None


def test_a_named_loads_only_subpipeline_starts_with_its_own_workers(tmp_path, monkeypatch):
    """A share counted over subpipelines the load does not name left a named subpipeline one worker while seven stood idle."""
    monkeypatch.setattr(chain, "carried", lambda subpipelines, capacity="local": (8, "store"))
    checked(monkeypatch, chain, "external_loads", lambda: set())
    subpipelines = [_subpipeline(f"s{n}") for n in range(20)]
    state = tmp_path / "state.log"
    chain.begin_load(state, ["s0"])
    assert chain.take(subpipelines, state, "1")[0]["name"] == "s0" and chain.lane_share(subpipelines, state) == 8


def test_a_priority_1_subpipeline_starts_with_its_own_workers_and_another_with_its_share(tmp_path, monkeypatch):
    checked(monkeypatch, chain, "external_loads", lambda: set())
    shares = {}

    def attempt(subpipeline, env, state, share=None, give_back=False, granted=None):
        shares[subpipeline["name"]] = share is not None
        chain.note(f"{subpipeline['name']} done: Done", state)
        return True
    checked(monkeypatch, chain, "run_attempts", attempt)
    state = tmp_path / "state.log"
    chain.begin_load(state)
    assert chain.run_lane([{**_subpipeline("long"), "priority": 1}, _subpipeline("other")], {}, state, "1")
    assert shares == {"long": False, "other": True}


def test_a_paused_lane_gives_back_a_subpipeline_it_had_not_started_so_another_takes_it(tmp_path, monkeypatch):
    checked(monkeypatch, chain, "external_loads", lambda: set())
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    subpipelines = [{**_subpipeline("a1"), "workers": 1, "attempts": 1}]
    checked(monkeypatch, chain, "load_jobs", lambda: subpipelines)
    state = tmp_path / "state.log"
    chain.begin_load(state)
    taken = chain.take(subpipelines, state, "1")[0]
    chain.load_limits.keep(state, {"paused_lanes": ["1"]})
    assert chain.run_attempts(taken, {}, state, give_back=True) is None
    chain.note("a1 given back by lane 1", state)
    assert chain.take(subpipelines, state, "2")[0]["name"] == "a1"


def test_a_lane_numbered_past_a_lowered_count_still_records_the_subpipeline_it_held(tmp_path, monkeypatch):
    """The lane count follows the store's workers, which a limit may lower while a load runs: a dead lane above it was
    refused, its subpipeline stayed taken and the other lanes waited on it for ever."""
    monkeypatch.setattr(chain, "LOGS", tmp_path)
    (tmp_path / "worker.env").write_text("")
    monkeypatch.setattr(chain, "STORES", tmp_path)
    monkeypatch.setattr(chain, "RUN", "low")
    checked(monkeypatch, chain.subprocess, "Popen", lambda *a, **k: None)
    checked(monkeypatch, chain, "lane_count", lambda subpipelines, capacity="local", stated=None: 4)
    monkeypatch.syspath_prepend(str(ROOT / "skills/data-operations/scripts"))
    import readiness

    checked(monkeypatch, readiness, "image_commit", lambda root: "abc")
    checked(monkeypatch, readiness, "gate", lambda *a: "")
    state = tmp_path / "chain-low.log"
    chain.begin_load(state)
    chain.note("company taken by lane 7", state)
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--run", "low", "--lane", "7", "--mark-stopped"])
    assert chain.main() == 0 and "company" in chain.failed_subpipelines(state)


def test_a_subpipeline_that_cannot_run_now_is_not_taken_by_any_lane(tmp_path):
    state = tmp_path / "state.log"
    chain.begin_load(state)
    subpipelines = [_subpipeline("a1")]
    assert chain.take(subpipelines, state, "1", admitted=lambda subpipeline: 0) == (None, True)
    assert "taken by lane" not in state.read_text() and chain.taken_by(state) == {}
    subpipeline, _ = chain.take(subpipelines, state, "1", admitted=lambda subpipeline: 3)
    assert (subpipeline["name"], subpipeline["granted"]) == ("a1", 3) and chain.taken_by(state) == {"a1": "1"}


def test_a_lane_takes_the_next_ready_subpipeline_that_fits_when_the_first_cannot_run(tmp_path):
    state = tmp_path / "state.log"
    chain.begin_load(state)
    subpipelines = [{**_subpipeline("big"), "priority": 2}, {**_subpipeline("small"), "priority": 3}]
    subpipeline, _ = chain.take(subpipelines, state, "1", admitted=lambda one: 0 if one["name"] == "big" else 2)
    assert (subpipeline["name"], subpipeline["granted"]) == ("small", 2) and chain.taken_by(state) == {"small": "1"}


def test_no_lane_takes_a_subpipeline_behind_a_priority_one_subpipeline_that_cannot_run(tmp_path):
    state = tmp_path / "state.log"
    chain.begin_load(state)
    subpipelines = [{**_subpipeline("urgent"), "priority": 1}, {**_subpipeline("small"), "priority": 3}]
    asked = []
    assert chain.take(subpipelines, state, "1", admitted=lambda one: asked.append(one["name"]) or 0) == (None, True)
    assert asked == ["urgent"] and chain.taken_by(state) == {}


def test_a_non_waiting_admission_answers_zero_at_once_when_memory_is_short(tmp_path):
    waited = []
    granted = chain.admit(4, 0.5, tmp_path / "gate", free=lambda: 0.1, running=lambda: True, pressed=lambda: False,
                          sleep=waited.append, wait=False)
    assert granted == 0 and waited == []


def test_a_non_waiting_admission_answers_zero_at_once_while_another_holds_the_gate(tmp_path):
    gate = tmp_path / "gate"
    with gate.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        granted = chain.admit(4, 0.5, gate, free=lambda: 99.0, running=lambda: True, pressed=lambda: False,
                              sleep=lambda seconds: None, wait=False)
    assert granted == 0


def test_a_plan_says_when_the_revision_it_would_give_is_held_already_and_what_to_do():
    advice = chain.revision_advice(5, {"example.v1": (40, 9), "other.v1": (2, 6)})
    assert "revision 5 already holds 42 records of example.v1, other.v1" in advice and "a source whose rules changed since then" in advice
    assert "force publish" in advice and "above 9" in advice
    assert chain.revision_advice(5, {}) == ""      # nothing is held at that revision


def test_a_plan_line_carries_the_advice_when_the_plan_names_a_revision_the_store_holds(monkeypatch):
    body = '{"documents": 7, "bundles": 2, "blocked": null, "finishable_runs": [], "left_as_they_are": {}, "revision": 5}'
    checked(monkeypatch, chain.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": body, "stderr": ""})())
    checked(monkeypatch, chain, "held_at", lambda env, codes, revision: {"example.v1": (40, 5)} if (codes, revision) == (["example.v1"], 5) else {})
    checked(monkeypatch, chain, "dataset_codes", lambda source: ["example.v1"])
    line = chain.plan(BY_NAME["company"], {})
    assert line.startswith("documents 7 bundles 2 blocked None open runs: 0 to finish first, 0 left") and "revision 5 already holds 40 records" in line


def test_the_datasets_a_source_states_are_the_codes_the_stage_holds_its_records_under():
    assert "openfigi.security.v4" in chain.dataset_codes("openfigi")
    assert chain.dataset_codes("sec.nport.security") == ["sec.nport.security.v2"]


class _Connection:
    def __init__(self, row, fail=False):
        self.row, self.fail, self.statements = row, fail, []

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        if self.fail:
            raise OSError("down")
        self.statements.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.row

    def close(self):
        pass


def test_the_stage_is_scanned_once_a_source_for_the_revision_and_an_unreadable_store_is_not_read_as_nothing_held(monkeypatch):
    import psycopg2

    chain._held_at.cache_clear()
    reading = _Connection((40, 9))
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: reading)
    assert chain._held_at("postgresql://invented", "example.v1", 5) == (40, 9)
    assert chain._held_at("postgresql://invented", "example.v1", 5) == (40, 9)          # the second is the cache's
    scan = [params for sql, params in reading.statements if "FROM (SELECT" in sql]
    assert scan == [(5, "example.v1")]
    chain._held_at.cache_clear()
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: _Connection(None, fail=True))
    assert chain._held_at("postgresql://invented", "example.v1", 6) is None
    monkeypatch.setattr(chain, "data_url", lambda env: "postgresql://invented")
    monkeypatch.setattr(chain, "_held_at", lambda url, code, revision: None)
    assert chain.held_at({}, ["example.v1"], 6) is None


def test_a_plan_line_says_when_the_revision_could_not_be_compared(monkeypatch):
    body = '{"documents": 7, "bundles": 2, "blocked": null, "finishable_runs": [], "left_as_they_are": {}, "revision": 5}'
    checked(monkeypatch, chain.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": body, "stderr": ""})())
    checked(monkeypatch, chain, "held_at", lambda env, codes, revision: None)
    checked(monkeypatch, chain, "dataset_codes", lambda source: ["example.v1"])
    assert chain.plan(BY_NAME["company"], {}).endswith("| revision not compared: the store could not be read")


def _named(tmp_path, monkeypatch, folders: dict) -> dict:
    """An invented source with a whole folder then daily folders, each listing the files given."""
    path, sources = _chain_with_sources(tmp_path, [{"name": "a", "source": "s", "target": "t", "minutes": 2, "workers": 1, "bundles": 1}], {"s": {"inputs": {
        "all": {"folder": "s/all", "capture_name": ""}, "daily": {"folders": "s/daily-*"}}}})
    (sources / "s" / "source.yaml").write_text(yaml.safe_dump({"bookkeeping": {"targets": {"t": {}}}}))
    captures = tmp_path / "captures"
    for name, files in folders.items():
        dated(captures, f"s/{name}", None if name == "all" else {"revision": 1})
        (captures / "s" / name / "receipts.jsonl").write_text("".join(json.dumps({"file": f, "sha256": "0"}) + "\n" for f in files))
    monkeypatch.setattr(chain, "CAPTURES", str(captures))
    (subpipeline,) = chain.load_jobs(path, sources)
    return subpipeline


def test_named_documents_load_from_the_newest_folder_that_lists_each_and_from_no_other(tmp_path, monkeypatch):
    subpipeline = _named(tmp_path, monkeypatch, {"all": ["1.json", "2.json", "3.json"], "daily-1": ["1.json"],
                                                 "daily-2": ["1.json"], "daily-3": ["4.json"]})
    monkeypatch.setenv(chain.DOCUMENTS, "1.json,2.json")

    found = chain.loads(subpipeline)

    assert [(one["delivery"], one["documents"]) for one in found] == [("all", ["2.json"]), ("daily-2", ["1.json"])]
    arguments = chain.arguments(found[1])
    assert arguments[arguments.index("--document") + 1] == "1.json" and arguments.count("--document") == 1


def test_a_named_document_no_folder_lists_stops_the_load_and_is_named(tmp_path, monkeypatch):
    subpipeline = _named(tmp_path, monkeypatch, {"all": ["1.json"]})
    monkeypatch.setenv(chain.DOCUMENTS, "1.json,9.json")

    with pytest.raises(ValueError, match="9.json"):
        chain.loads(subpipeline)
    code, text = chain.run_deliveries(subpipeline, {}, tmp_path / "log")
    assert code != 0 and "Load stopped" in text and "9.json" in text


def test_a_load_that_names_no_document_takes_every_delivery_whole(tmp_path, monkeypatch):
    subpipeline = _named(tmp_path, monkeypatch, {"all": ["1.json"], "daily-1": ["1.json"]})
    monkeypatch.delenv(chain.DOCUMENTS, raising=False)

    found = chain.loads(subpipeline)

    assert [one["delivery"] for one in found] == ["all", "daily-1"] and not any("--document" in chain.arguments(one) for one in found)


def test_a_plan_of_a_document_no_folder_lists_says_so_instead_of_failing(tmp_path, monkeypatch):
    subpipeline = _named(tmp_path, monkeypatch, {"all": ["1.json"]})
    monkeypatch.setenv(chain.DOCUMENTS, "9.json")

    assert chain.plan(subpipeline, {}) == "Load stopped: a: no captured folder lists 9.json"


def test_a_load_naming_one_of_two_subpipelines_of_one_source_and_target_takes_the_one_it_names(tmp_path, monkeypatch):
    """A subpipeline the load does not name claims no source and target: before it could, a priority 1 subpipeline of the
    same pair, outside the load, left the named one never ready and every lane waiting."""
    state = tmp_path / "state.log"
    state.write_text("12-10 16:38:53 ET load begins: named\n")
    checked(monkeypatch, chain, "external_loads", set)
    whole = {**_subpipeline("whole", source="one"), "priority": 1}
    named = _subpipeline("named", source="one")
    taken, more = chain.take([whole, named], state, "1")
    assert taken is not None and taken["name"] == "named"
