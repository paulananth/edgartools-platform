"""A running load raises a subpipeline's workers while a lane stands idle and memory is free, and a killed attempt starts again
with fewer, so nobody has to watch the run to find either."""

import contextlib

import pytest

import load_jobs

SUBPIPELINE = {"name": "big", "source": "s", "target": "t", "workers": 2, "attempts": 3, "minutes": 60, "bundles": 1}


def wish(count=2, **given):
    room = {"idle_lane": True, "pressed": False, "killed": False}
    return load_jobs.raise_wish({**SUBPIPELINE, "max_workers": 8, **given.pop("subpipeline", {})}, count, **{**room, **given})


def test_a_running_subpipeline_asks_for_one_step_more_when_a_lane_stands_idle():
    assert wish(2) == 4
    assert wish(7) == 8  # never above its own most


def test_it_asks_for_no_more_while_another_subpipeline_can_start_or_the_machine_is_pressed_or_it_was_killed():
    assert wish(2, idle_lane=False) is None
    assert wish(2, pressed=True) is None
    assert wish(2, killed=True) is None
    assert wish(8) is None  # already at its most


def test_a_subpipeline_without_a_most_is_held_to_what_the_store_carries(monkeypatch):
    monkeypatch.setattr(load_jobs, "store_workers", lambda *a, **k: 6)
    assert wish(4, subpipeline={"max_workers": None}) == 6


def test_a_most_above_what_the_store_carries_is_held_to_the_store(monkeypatch):
    monkeypatch.setattr(load_jobs, "store_workers", lambda *a, **k: 6)
    assert wish(4, subpipeline={"max_workers": 16}) == 6


def test_a_kill_in_the_run_log_is_found_for_that_subpipeline_only():
    text = "12-17 19:00:48 ET big attempt 1 stopped rc=-9: killed\n12-17 19:01:00 ET small attempt 1 stopped rc=1: x\n"
    assert load_jobs.killed_in(text, "big")
    assert not load_jobs.killed_in(text, "small")
    assert not load_jobs.killed_in(text, "bi")  # a name that is part of another


def test_a_kill_through_a_shell_counts_alike():
    assert load_jobs.killed_in("12-17 19:00:48 ET big attempt 2 stopped rc=137: x\n", "big")


@pytest.mark.parametrize("bad", [0, -1, 2.5, "4"])
def test_the_most_a_subpipeline_may_have_is_a_whole_number_from_one(bad, tmp_path, monkeypatch):
    monkeypatch.setattr(load_jobs, "resolve_input", lambda definition, sources: definition)
    file = tmp_path / "jobs.yaml"
    file.write_text(f"capture_label: x\nsubpipelines:\n- name: big\n  source: s\n  target: t\n  minutes: 5\n  attempts: 1\n  max_workers: {bad!r}\n")
    with pytest.raises(ValueError, match="max_workers"):
        load_jobs.load_jobs(file, tmp_path)


def run_with(results, monkeypatch, tmp_path):
    """Run the attempts of one subpipeline whose attempts end as `results` say; the workers each attempt was asked for, and the state."""
    asked, results = [], iter(results)
    monkeypatch.setattr(load_jobs, "LOGS", tmp_path)
    monkeypatch.setattr(load_jobs, "STORES", tmp_path)
    monkeypatch.setattr(load_jobs, "wait_for", lambda *a, **k: False)
    monkeypatch.setattr(load_jobs, "may_start", lambda *a, **k: True)
    monkeypatch.setattr(load_jobs, "wanted", lambda subpipeline, state, share: 8)
    monkeypatch.setattr(load_jobs, "take_move", lambda *a, **k: None)
    monkeypatch.setattr(load_jobs, "sampled_peak", lambda *a, **k: contextlib.nullcontext([0.0]))

    def admit(subpipeline, state, want, had=None, fresh=False):
        asked.append(want)
        return want

    monkeypatch.setattr(load_jobs, "admit_for", admit)

    def deliveries(subpipeline, env, log):
        log.write_text("")
        return next(results)

    monkeypatch.setattr(load_jobs, "run_deliveries", deliveries)
    state = tmp_path / "state.log"
    state.write_text("")
    done = load_jobs.run_attempts({**SUBPIPELINE, "workers": 8, "attempts": 4}, {}, state)
    return done, asked, state.read_text()


def test_a_killed_attempt_starts_again_with_half_of_the_workers(monkeypatch, tmp_path):
    done, asked, text = run_with([(-9, "big stopped"), (0, "Done: ok")], monkeypatch, tmp_path)
    assert done is True
    assert asked == [8, 4]
    assert "was killed with 8 workers: its next attempt starts with at most 4" in text


def test_a_second_kill_halves_again_and_is_not_given_up_as_pointless(monkeypatch, tmp_path):
    kills = [(-9, "big stopped")] * 2 + [(0, "Done: ok")]
    done, asked, _ = run_with(kills, monkeypatch, tmp_path)
    assert done is True
    assert asked == [8, 4, 2]


@pytest.mark.parametrize("named, raised", [("big", True), ("big,other", False)])
def test_a_load_of_named_subpipelines_raises_a_running_one_when_none_of_its_own_can_start(named, raised, monkeypatch, tmp_path):
    """`other` could start in any load that names it; a load that does not name it leaves no lane waiting for it."""
    jobs = [{**SUBPIPELINE, "bundles": 4}, {**SUBPIPELINE, "name": "other", "target": "u"}]
    state = tmp_path / "chain.log"
    state.write_text(f"12-22 10:00:00 ET load begins: {named}\n12-22 10:00:00 ET big taken by lane 1\n12-22 10:00:01 ET big attempt 1 start with 1 of its 2 workers\n")
    log = ["Bundle 1/4: 5 of 5 documents to load\n"]
    asked = []
    monkeypatch.setattr(load_jobs, "process_listing", lambda: "")
    monkeypatch.setattr(load_jobs, "load_workers", lambda *_: 1)
    monkeypatch.setattr(load_jobs, "measure_store", lambda *_: None)
    monkeypatch.setattr(load_jobs, "session_charges", lambda *_, **__: {})
    monkeypatch.setattr(load_jobs, "database_load", lambda *_: None)
    monkeypatch.setattr(load_jobs, "store_note", lambda *_: None)
    monkeypatch.setattr(load_jobs, "store_left", lambda *_: None)
    monkeypatch.setattr(load_jobs, "unreached_peaks", lambda *_: 0.0)
    monkeypatch.setattr(load_jobs, "free_gb", lambda: 8.0)
    monkeypatch.setattr(load_jobs, "machine_pressure", lambda: "low")
    monkeypatch.setattr(load_jobs, "store_workers", lambda: 32)
    monkeypatch.setattr(load_jobs, "subpipeline_log_text", lambda _: "".join(log))
    monkeypatch.setattr(load_jobs, "ask_move", lambda subpipeline, count, _: asked.append((subpipeline["name"], count)) or True)
    memory = load_jobs.Memory()

    load_jobs.control_cycle(jobs, state, memory)
    log.append("  run 7 complete in 1.0 min\n")  # a bundle has just completed: the moment a move abandons next to nothing
    load_jobs.control_cycle(jobs, state, memory)

    assert asked == ([("big", 3)] if raised else [])

    load_jobs.control_cycle(jobs, state, memory)  # the restarted load is seen at its bundle count
    log.append("  run 8 complete in 1.0 min\n")  # the next bundle: another restart would cost more than it gives
    load_jobs.control_cycle(jobs, state, memory)

    assert asked == ([("big", 3)] if raised else [])
