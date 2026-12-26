"""The finish reads the finished subpipelines' runs into the data quality audit; an audit that fails leaves the load done."""

import load_jobs
from tests.support.patching import checked


def finished(monkeypatch, tmp_path, run_of, code=0):
    commands = []
    checked(monkeypatch, load_jobs, "run", lambda args, env, log=None, append=False: commands.append(args) or (
        code if args[:2] == ["rules", "quality-audit"] else 0))
    checked(monkeypatch, load_jobs, "note", lambda message, state: None)
    checked(monkeypatch, load_jobs, "load_jobs", lambda: [{"name": "done-one"}, {"name": "not-run"}])
    checked(monkeypatch, load_jobs, "done_subpipelines", lambda state, lines=None: {"done-one"})
    checked(monkeypatch, load_jobs, "run_to_publish", run_of)
    assert load_jobs.finish({}, tmp_path / "state")
    return [c for c in commands if c[:2] == ["rules", "quality-audit"]]


def test_the_finished_subpipelines_runs_are_audited(monkeypatch, tmp_path):
    audits = finished(monkeypatch, tmp_path, lambda subpipeline: f"run-of-{subpipeline['name']}")
    assert audits == [["rules", "quality-audit", "--bookkeeping-run", "run-of-done-one"]]


def test_a_failed_audit_leaves_the_load_done(monkeypatch, tmp_path):
    assert finished(monkeypatch, tmp_path, lambda subpipeline: "r", code=1)
