"""The finish builds the derived tables with as many workers as the memory free now carries, less a share for the links
build running beside it, one a core at most."""

import load_jobs
from tests.support.patching import checked


def derive_command(monkeypatch, tmp_path, free, cores):
    commands = []
    checked(monkeypatch, load_jobs, "run", lambda args, env, log=None, append=False: commands.append(args) or 0)
    checked(monkeypatch, load_jobs, "note", lambda message, state: None)
    checked(monkeypatch, load_jobs, "free_gb", lambda root=None, meminfo=None: free)
    monkeypatch.setattr(load_jobs.os, "cpu_count", lambda: cores)
    assert load_jobs.finish({}, tmp_path / "state")
    return next(c for c in commands if c[:2] == ["silver", "derive"])


def test_the_derive_takes_a_worker_for_each_gigabyte_and_a_half_free_but_the_one_beside_it(monkeypatch, tmp_path):
    assert derive_command(monkeypatch, tmp_path, free=9.0, cores=8) == ["silver", "derive", "--workers", "5"]


def test_the_derive_takes_no_more_workers_than_cores(monkeypatch, tmp_path):
    assert derive_command(monkeypatch, tmp_path, free=16.0, cores=2) == ["silver", "derive", "--workers", "2"]


def test_the_derive_takes_one_worker_when_memory_is_short_or_unread(monkeypatch, tmp_path):
    assert derive_command(monkeypatch, tmp_path, free=0.2, cores=8) == ["silver", "derive", "--workers", "1"]
    assert derive_command(monkeypatch, tmp_path, free=None, cores=8) == ["silver", "derive", "--workers", "1"]
