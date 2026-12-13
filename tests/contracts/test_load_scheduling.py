"""Configured loads honor dependencies and keep resume state scoped to the current store."""

import load_jobs


def test_a_failed_dependency_blocks_its_descendants_but_leaves_other_loads_ready():
    pipeline = [
        {"name": "prepare", "source": "first", "target": "prepare", "minutes": 1, "waits_for": []},
        {"name": "master", "source": "first", "target": "master", "minutes": 1, "waits_for": ["prepare"]},
        {"name": "publish", "source": "first", "target": "publish", "minutes": 1, "waits_for": ["master"]},
        {"name": "other", "source": "second", "target": "master", "minutes": 1, "waits_for": []},
    ]
    assert set(load_jobs.ready(pipeline, done=set(), running=set(), failed={"prepare"}, free=4)) == {"other"}
    assert set(load_jobs.ready(pipeline, done={"prepare"}, running=set(), failed=set(), free=4)) == {
        "master", "other",
    }
    assert load_jobs.blocked(pipeline, failed={"prepare"}) == {"master", "publish"}


def test_a_rebuilt_store_cannot_inherit_completed_loads_at_the_same_address(tmp_path):
    state = tmp_path / "load.log"
    assert load_jobs.ensure_store(state, "bbbb2222", generation="1001") == "fresh"
    with state.open("a") as log:
        log.write("11-18 06:40:00 ET company done: Done\n")
    assert load_jobs.ensure_store(state, "bbbb2222", generation="1001") == "same"
    assert load_jobs.done_subpipelines(state) == {"company"}

    assert load_jobs.ensure_store(state, "bbbb2222", generation="2002") == "set aside"
    assert load_jobs.done_subpipelines(state) == set()
    assert load_jobs.done_subpipelines(tmp_path / "load.log.bbbb2222-1001") == {"company"}
