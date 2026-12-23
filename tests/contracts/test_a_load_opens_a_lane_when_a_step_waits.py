"""Nobody sets a load's lanes: one opens whenever a ready subpipeline waits and no open lane is idle, for as long as the load runs.
Whether the subpipeline fits the machine and the store is its admission's, so a machine with no room opens no more."""
import json

import activity_worker
import load_jobs as jobs
import load_scale
import pytest

from tests.support.patching import checked

WARDS = [{"name": f"ward-{n}", "source": f"clinic-{n}", "target": "beds", "workers": 1, "minutes": 5} for n in range(1, 61)]


@pytest.fixture
def load(tmp_path):
    """A load of named wards whose state file the test writes, line by line."""
    state = tmp_path / "chain-load.log"

    def begin(*names):
        assert jobs.begin(WARDS, state, list(names)) == 0
        return state
    return begin


def takes(state, name, lane):
    jobs.note(f"{name} taken by lane {lane}", state)


def test_the_first_lane_opens_and_the_next_waits_until_it_has_work(load):
    state = load("ward-1", "ward-2", "ward-3")
    assert jobs.another_lane(WARDS, state, set(), "1") is True
    assert jobs.another_lane(WARDS, state, {"1"}, "2") is False  # lane 1 is idle: the machine has shown no room for more
    takes(state, "ward-1", "1")
    assert jobs.another_lane(WARDS, state, {"1"}, "2") is True


def test_lanes_open_while_the_load_runs_as_steps_become_ready(tmp_path):
    chain = [WARDS[0], {**WARDS[1], "waits_for": ["ward-1"]}, {**WARDS[2], "waits_for": ["ward-1"]}]
    state = tmp_path / "chain-load.log"
    assert jobs.begin(chain, state, ["ward-1", "ward-2", "ward-3"]) == 0
    takes(state, "ward-1", "1")
    assert jobs.another_lane(chain, state, {"1"}, "2") is False  # nothing is ready beside it
    jobs.note("ward-1 done: 1 new", state)
    takes(state, "ward-2", "1")
    assert jobs.another_lane(chain, state, {"1"}, "2") is True


def test_a_slot_ends_when_every_step_is_taken(load):
    state = load("ward-1")
    takes(state, "ward-1", "1")
    assert jobs.another_lane(WARDS, state, {"1"}, "2") is None


def test_a_lane_opens_to_record_what_a_broken_lane_left_blocked(tmp_path):
    chain, state = [WARDS[0], {**WARDS[1], "waits_for": ["ward-1"]}], tmp_path / "chain-load.log"
    assert jobs.begin(chain, state, ["ward-1", "ward-2"]) == 0
    takes(state, "ward-1", "1")
    jobs.note("ward-1 stopped: not done, lane 1 broke", state)
    assert jobs.another_lane(chain, state, set(), "2") is True
    jobs.take(chain, state, "2")
    assert "ward-2 stopped: blocked by ward-1" in state.read_text()
    assert jobs.another_lane(chain, state, set(), "3") is None


def test_a_stated_cap_shares_the_workers_over_the_lanes_it_allows(load, monkeypatch):
    state = load(*(ward["name"] for ward in WARDS[:20]))
    checked(monkeypatch, jobs, "carried", lambda *_, **__: (16, "store"))
    assert jobs.lane_share(WARDS, state) == 1
    jobs.load_limits.keep(state, {"lanes": 2})
    assert jobs.lane_share(WARDS, state) == 8


def test_a_paused_lane_is_neither_opened_nor_counted_as_idle(load):
    state = load("ward-1", "ward-2")
    jobs.load_limits.keep(state, {"paused_lanes": ["1"]})
    assert jobs.another_lane(WARDS, state, set(), "1") is False
    assert jobs.another_lane(WARDS, state, {"1"}, "2") is True


def test_a_draining_load_opens_one_lane_to_record_what_is_left(load):
    state = load("ward-1", "ward-2")
    jobs.load_limits.keep(state, {"drain": True, "paused_lanes": ["1"]})
    assert jobs.another_lane(WARDS, state, set(), "1") is True


def test_a_stated_ceiling_reaches_the_running_load_both_ways(load):
    state = load("ward-1", "ward-2", "ward-3")
    takes(state, "ward-1", "1")
    jobs.load_limits.keep(state, {"lanes": 1})
    assert jobs.take(WARDS, state, "2") == (None, True)
    jobs.load_limits.keep(state, {})
    assert jobs.take(WARDS, state, "2")[0]["name"] == "ward-2"


@pytest.mark.parametrize("asked, slots", [(["ward-1", "ward-9", "ward-20"], 3), (None, 40)])
def test_a_load_has_a_slot_for_each_step_it_names_up_to_what_a_map_runs_at_once(monkeypatch, asked, slots):
    checked(monkeypatch, jobs, "load_jobs", lambda *_, **__: WARDS)
    names = activity_worker.lanes({"action": "lanes", "steps": asked})
    assert (len(names), names[0], names[-1]) == (slots, "1", str(slots))


def test_the_lanes_of_a_prerequisite_check_together_check_each_named_step_once(monkeypatch, capsys):
    checked(monkeypatch, jobs, "load_jobs", lambda *_, **__: WARDS)
    checked(monkeypatch, jobs, "prerequisites", lambda subpipeline, env: "ready")
    checked(monkeypatch, jobs, "load_env", lambda path: {})
    monkeypatch.setattr(jobs.subprocess, "Popen", lambda *_, **__: None)
    monkeypatch.setattr(jobs.os, "cpu_count", lambda: 4)
    names = sorted(ward["name"] for ward in WARDS[5:15])
    lanes = activity_worker.lanes({"action": "lanes", "steps": names, "prerequisites": True})
    assert len(lanes) == 4
    for lane in lanes:
        monkeypatch.setattr(activity_worker.sys, "argv", ["load_jobs.py", "--prerequisites", "--lane", lane, "--subpipelines", ",".join(names)])
        assert jobs.main() == 0
    assert sorted(line.split()[0] for line in capsys.readouterr().out.splitlines()) == names


class Client:
    """Step Functions, as a slot sees it: what it is told of a task."""

    class exceptions:
        class TaskTimedOut(Exception):
            pass

    def __init__(self):
        self.told = []

    def send_task_heartbeat(self, taskToken):
        self.told.append("beat")

    def send_task_success(self, taskToken, output):
        self.told.append(json.loads(output))

    def send_task_failure(self, taskToken, **why):
        self.told.append(why)


def test_a_waiting_slot_holds_its_task_starts_no_process_and_ends_with_the_load():
    answers = iter([False, False, None])
    client, started = Client(), []
    slots = activity_worker.Slots(lambda opened, lane: next(answers), every=0)
    code = activity_worker.run_task(client, "token", {"action": "lane", "lane": "2"}, started.append, every=0, slots=slots)
    assert (code, started, client.told) == (0, [], ["beat", "beat", {"exit": 0, "action": "lane", "lane": "2"}])


def test_a_failed_heartbeat_does_not_fail_a_waiting_slot():
    class Unreachable(Client):
        def send_task_heartbeat(self, taskToken):
            raise ConnectionError
    answers = iter([False, None])
    client = Unreachable()
    slots = activity_worker.Slots(lambda opened, lane: next(answers), every=0)
    assert activity_worker.run_task(client, "token", {"action": "lane", "lane": "2"}, every=0, slots=slots) == 0
    assert client.told == [{"exit": 0, "action": "lane", "lane": "2"}]


def test_every_lane_of_a_forced_load_has_its_one_time_and_the_next_load_has_none(monkeypatch):
    monkeypatch.delenv(jobs.FORCE, raising=False)
    checked(monkeypatch, jobs, "load_jobs", lambda *_, **__: WARDS)
    checked(monkeypatch, jobs, "forced_at", lambda: "2026-12-21T17:00:00+00:00")
    times = []

    class Lane:
        def __init__(self, argv):
            times.append(activity_worker.os.environ.get(jobs.FORCE))

        def wait(self, timeout=None):
            return 0
    slots = activity_worker.Slots(lambda opened, lane: True, every=0)
    for force in (True, False):
        for task in ({"action": "lanes", "force": True}, {"action": "begin", "steps": ["ward-1"], "force": force}, {"action": "lane", "lane": "1", "force": force}):
            activity_worker.run_task(Client(), "token", task, Lane, slots=slots)
    assert times == ["2026-12-21T17:00:00+00:00"] * 4 + [None] * 2


def test_a_slot_whose_lane_ended_is_no_longer_counted_open():
    seen = []
    slots = activity_worker.Slots(lambda opened, lane: seen.append(set(opened)) or True, every=0)

    class Ended:
        def __init__(self, argv):
            pass

        def wait(self, timeout=None):
            return 0
    for lane in ("1", "2"):
        activity_worker.run_task(Client(), "token", {"action": "lane", "lane": lane}, Ended, slots=slots)
    assert seen == [set(), set()]


ROOM, TASK = [{"idle": 60.0, "wait": 1.0, "locks": 0.0}] * 2, {"cpu": 0.4, "memory": 0.4}
BUSY = [{"idle": 5.0, "wait": 1.0, "locks": 0.0}] * 2


@pytest.mark.parametrize("database, store, ceiling, change", [
    (ROOM, {"in_use": 8, "limit": 8, "lanes": 6}, None, {"store_workers": 10}),  # the lanes follow the workers
    (ROOM, {"in_use": 5, "limit": 8, "lanes": 4}, 4, {"lanes": 6}),  # the ceiling alone holds steps back
    (ROOM, {"in_use": 8, "limit": 8, "lanes": 4}, 4, {"store_workers": 10, "lanes": 6}),
    (ROOM, {"in_use": 5, "limit": 8, "lanes": 3}, 4, None),
    (BUSY, {"in_use": 8, "limit": 8, "lanes": 4}, 4, {"store_workers": 6}),
])
def test_the_scaler_raises_whichever_limit_holds_steps_back(database, store, ceiling, change):
    assert load_scale.suggest(database, TASK, store, 8, ceiling)[0] == change


def test_a_lane_ceiling_needs_a_reason_and_lifting_it_does_not():
    assert jobs.load_limits.scales_down({}, {"lanes": 16}, 8, {}) == ["the most lanes at work"]
    assert jobs.load_limits.scales_down({"lanes": 16}, {}, 8, {}) == []
