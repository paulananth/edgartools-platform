"""The finish reads the runs Bookkeeping completed in this load into the data quality audit; an audit that fails leaves
the load done. Invented."""
import load_jobs
from tests.support.patching import checked


def row(run_id, name, completed, state="complete"):
    return {"run_id": run_id, "name": name, "target": "silver", "state": state,
            "created_at": completed or "2999-01-01T00:00:00+00:00", "completed_at": completed}


ROWS = [row("one", "invented.a", "2999-01-01T00:00:00+00:00"), row("two", "invented.a", "2999-01-01T00:00:00"),
        row("open", "invented.a", None, "blocked"), row("old", "invented.a", "2000-01-01T00:00:00+00:00"),
        row("other", "invented.z", "2999-01-01T00:00:00+00:00")]


def finished(monkeypatch, tmp_path, rows, code=0, earlier=""):
    monkeypatch.setattr(load_jobs, "LOGS", tmp_path)
    commands, notes = [], []
    checked(monkeypatch, load_jobs, "run", lambda args, env, log=None, append=False: commands.append(args) or (
        code if args[:2] == ["rules", "quality-audit"] else 0))
    checked(monkeypatch, load_jobs, "note", lambda message, state: notes.append(message))
    checked(monkeypatch, load_jobs, "jobs_file", lambda: {"defaults": {"target": "silver"}, "subpipelines": [
        {"name": "loaded", "source": "invented.a"}, {"name": "twin", "source": "invented.a"},
        {"name": "silent", "source": "invented.b"}]})
    checked(monkeypatch, load_jobs, "bookkeeping_runs", lambda fresh=False: rows)
    state = tmp_path / "state"
    state.write_text(earlier + "01-01 00:00:01 ET load begins\n01-01 00:00:02 ET loaded attempt 1 start\n"
                     "01-01 00:00:03 ET silent attempt 1 start\n01-01 00:00:04 ET twin attempt 1 start\n"
                     "01-01 00:00:05 ET renamed attempt 1 start\n")
    assert load_jobs.finish({}, state)
    return [c for c in commands if c[:2] == ["rules", "quality-audit"]], notes


def test_every_run_this_load_completed_is_audited_and_what_is_not_counted_is_said(monkeypatch, tmp_path):
    (audit,), notes = finished(monkeypatch, tmp_path, ROWS)
    assert audit[2:] == ["--bookkeeping-run", "one", "--bookkeeping-run", "two"]
    assert "quality audit: 1 runs of this load not complete" in notes
    assert "quality audit: no run found for renamed, silent" in notes


def test_the_report_says_what_a_restart_leaves_out(monkeypatch, tmp_path):
    finished(monkeypatch, tmp_path, ROWS, earlier="01-01 00:00:00 ET load begins\n")
    report = (tmp_path / f"chain-{load_jobs.RUN}-quality.log").read_text()
    assert "not counted: runs completed before the load's last start are not counted" in report


def test_a_full_page_of_runs_says_the_older_ones_are_not_counted(monkeypatch, tmp_path):
    checked(monkeypatch, load_jobs, "runs_may_be_cut", lambda rows: True)
    _, notes = finished(monkeypatch, tmp_path, ROWS[:1])
    assert any("the older ones are not counted" in said for said in notes)


def test_a_failed_audit_leaves_the_load_done(monkeypatch, tmp_path):
    finished(monkeypatch, tmp_path, ROWS, code=1)
