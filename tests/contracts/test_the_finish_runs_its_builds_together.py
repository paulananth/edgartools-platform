"""The finish's builds (the lookups, the derived tables, the links tables) read the stored records and write tables of their own, so
they run together; the load is done only when every one exits 0."""

import threading

import load_jobs
from tests.support.patching import checked

BUILDS = 3


def finish(monkeypatch, tmp_path, codes=None):
    together = threading.Barrier(BUILDS, timeout=5)  # breaks unless every build is running at the same time
    ran = []

    def run(args, env, log=None, append=False):
        together.wait()
        ran.append(args[1])
        return (codes or {}).get(args[1], 0)

    checked(monkeypatch, load_jobs, "run", run)
    checked(monkeypatch, load_jobs, "free_gb", lambda root=None, meminfo=None: 1.0)
    state = tmp_path / "state"
    return load_jobs.finish({}, state), sorted(ran), state.read_text()


def test_the_lookups_the_derive_and_the_links_run_at_the_same_time(monkeypatch, tmp_path):
    done, ran, state = finish(monkeypatch, tmp_path)
    assert done and ran == ["build-lookups", "derive", "links"]
    assert state.rstrip().endswith("chain done")


def test_one_failed_build_stops_the_load_and_the_others_still_finish(monkeypatch, tmp_path):
    done, ran, state = finish(monkeypatch, tmp_path, codes={"derive": -9})
    assert not done and ran == ["build-lookups", "derive", "links"]
    assert "finish stopped: derived rc=-9" in state and "chain done" not in state
