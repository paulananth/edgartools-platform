"""A source whose target reads the date from the file name takes each captured folder its pattern finds, with no `delivery.json`:
a quarter captured later is loaded without a line added. Every source and folder here is invented."""
import pytest

import capture_folders
import load_jobs


@pytest.fixture
def pattern(tmp_path, monkeypatch):
    captures, sources = tmp_path / "captures", tmp_path / "sources"
    for quarter in ("2025q4", "2026q4"):
        folder = captures / "a.census" / quarter
        folder.mkdir(parents=True)
        (folder / f"{quarter}_census.zip").write_bytes(b"zip")
        (folder / capture_folders.RECEIPTS).write_text("{}\n")
    for name, delivered in (("dated", "\n      delivered: {key: '(?P<year>\\d{4})q(?P<quarter>[1-4])_census'}"), ("undated", "")):
        source = sources / name
        source.mkdir(parents=True)
        (source / "inputs.yaml").write_text("inputs:\n  quarters:\n    folders: 'a.census/*'\n")
        (source / "source.yaml").write_text(f"bookkeeping:\n  targets:\n    silver:\n      grain: run{delivered}\n")
    monkeypatch.setattr(load_jobs, "CAPTURES", str(captures))
    load_jobs.found.cache_clear()
    yield lambda source: load_jobs.resolve_input(
        {"name": "census", "source": source, "target": "silver", "minutes": 1, "capture_run": "run"}, sources)["deliveries"]
    load_jobs.found.cache_clear()


def test_each_captured_quarter_is_a_delivery_named_after_its_folder(pattern):
    assert [(one["delivery"], one["capture_run"]) for one in pattern("dated")] == [("2025q4", "run-2025q4"), ("2026q4", "run-2026q4")]


def test_a_folder_that_nothing_dates_is_still_refused(pattern):
    with pytest.raises(ValueError, match="no delivery.json"):
        pattern("undated")


def test_a_folder_that_states_no_rank_is_refused_beside_one_that_does(pattern, tmp_path):
    """Dated by its name it would rank below every folder that states a rank."""
    (tmp_path / "captures/a.census/2025q4" / capture_folders.DELIVERY).write_text('{"revision": 2026122500000000000}')
    with pytest.raises(ValueError, match="no delivery.json"):
        pattern("dated")
