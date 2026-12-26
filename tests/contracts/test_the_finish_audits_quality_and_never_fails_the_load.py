"""The finish reads every run of this load into the data quality audit; an audit that fails leaves the load done."""
import os

import load_jobs
from tests.support.patching import checked

ONE, TWO, THREE, OLD = (f"00000000-0000-0000-0000-00000000000{n}" for n in range(1, 5))


def said(*runs):
    return "".join(f"  run {run} complete\n" for run in runs)


def finished(monkeypatch, tmp_path, code=0):
    commands, notes = [], []
    monkeypatch.setattr(load_jobs, "LOGS", tmp_path)
    checked(monkeypatch, load_jobs, "run", lambda args, env, log=None, append=False: commands.append(args) or (
        code if args[:2] == ["rules", "quality-audit"] else 0))
    checked(monkeypatch, load_jobs, "note", lambda message, state: notes.append(message))
    state = tmp_path / "state"
    state.write_text("01-01 00:00:00 ET earlier done: loaded\n"
                     "01-01 00:00:01 ET load begins\n"
                     "01-01 00:00:02 ET loaded attempt 1 start\n"
                     "01-01 00:00:03 ET loaded attempt 2 start\n"
                     "01-01 00:00:04 ET silent attempt 1 start\n")
    log = tmp_path / f"chain-{load_jobs.RUN}-loaded.log"
    log.write_text(said(TWO, THREE))
    log.with_name(log.name + ".attempt-1").write_text(said(ONE, TWO))
    log.with_name(log.name + ".attempt-1.errors").write_text(said(OLD))
    stale = log.with_name(log.name + ".attempt-2")
    stale.write_text(said(OLD))
    os.utime(stale, (0, 0))  # left by an earlier load of the same label
    assert load_jobs.finish({}, state)
    return [c for c in commands if c[:2] == ["rules", "quality-audit"]], notes


def test_every_run_of_this_load_is_audited_and_no_other(monkeypatch, tmp_path):
    (audit,), notes = finished(monkeypatch, tmp_path)
    assert audit[2:] == [part for run in (ONE, TWO, THREE) for part in ("--bookkeeping-run", run)]
    assert "quality audit: no run found for silent" in notes


def test_a_failed_audit_leaves_the_load_done(monkeypatch, tmp_path):
    finished(monkeypatch, tmp_path, code=1)
