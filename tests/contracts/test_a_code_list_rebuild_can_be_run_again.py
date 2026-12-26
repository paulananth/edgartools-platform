"""A hosted rebuild run again under the same run id goes on past the code sets it had already completed."""
import importlib.util
from pathlib import Path

from bezalel.hosted_store_clear_progress import snapshot, start_run

ROOT = Path(__file__).resolve().parents[2]


def test_a_code_set_completed_by_the_first_run_stays_completed_in_the_second(tmp_path, monkeypatch):
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))
    spec = importlib.util.spec_from_file_location("reload_rdm", ROOT / "scripts/dev/reload_rdm.py")
    reload_rdm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reload_rdm)
    run = start_run()
    first, second = reload_rdm.ORDER[:2]
    reload_rdm.progress(run)(first, "completed")

    again = reload_rdm.progress(run)
    again(first, "running")
    again(first, "completed")
    again(second, "running")

    assert snapshot(run)["steps"]["rdm"]["units"] == {first: "completed", second: "running"}


def test_a_completed_set_that_fails_on_the_second_run_shows_the_step_failed(tmp_path, monkeypatch):
    monkeypatch.setenv("STORES_FOLDER", str(tmp_path))
    spec = importlib.util.spec_from_file_location("reload_rdm", ROOT / "scripts/dev/reload_rdm.py")
    reload_rdm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reload_rdm)
    run = start_run()
    for code_set in reload_rdm.ORDER:
        reload_rdm.progress(run)(code_set, "completed")

    reload_rdm.progress(run)(reload_rdm.ORDER[0], "failed")

    assert snapshot(run)["steps"]["rdm"]["state"] == "failed"
