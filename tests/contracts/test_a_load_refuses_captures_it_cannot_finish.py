"""Before its first step a load reads what it was not yet shown to read, and refuses with what to do; it never stops half way on it."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

import capture_reads
import load_jobs
import readiness
from tests.support.patching import checked

WHOLE, BROKEN = b"<informationTable></informationTable>", b"<informationTable>"


@pytest.fixture
def load(tmp_path, monkeypatch):
    """A load of two captured days; `write` puts a day's one table on disk."""
    logs = tmp_path / "logs"
    logs.mkdir()
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    monkeypatch.setattr(load_jobs, "LOGS", logs)
    checked(monkeypatch, load_jobs, "missing_periods", lambda subpipelines, named: [])  # which days should be here is another check's

    def write(day, body):
        key = "cik=1/accession=a/information_table.xml"
        (tmp_path / day / key).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / day / key).write_bytes(body)
        (tmp_path / day / "receipts.jsonl").write_text(json.dumps({"key": key, "sha256": hashlib.sha256(body).hexdigest()}) + "\n")

    def begin(first=1, second=2, prerequisites=False, names=("one", "two")):
        subpipeline = {"name": "holdings", "source": "sec.thirteenf.securities", "deliveries": [
            {"delivery": names[0], "capture": "one", "revision": first}, {"delivery": names[1], "capture": "two", "revision": second}]}
        return load_jobs.begin([subpipeline], logs / "chain.log", ["holdings"], prerequisites=prerequisites)
    begin.write, begin.logs = write, logs
    write("one", WHOLE)
    write("two", WHOLE)
    return begin


def test_a_document_no_load_can_read_refuses_it_and_says_what_to_do(load, capsys):
    load.write("two", BROKEN)
    assert load() == 2
    said = capsys.readouterr().err
    assert "two/cik=1/accession=a/information_table.xml: malformed" in said
    assert f"set_aside: {{{hashlib.sha256(BROKEN).hexdigest()}: " in said  # the line to state, once the provider is known to have filed it so
    assert not (load.logs / "chain.log").exists()  # no load began


def test_two_days_that_share_a_rank_refuse_it(load, capsys):
    assert load(first=7, second=7) == 2
    assert "one and two share revision 7" in capsys.readouterr().err


def test_an_older_quarter_that_ranks_above_a_newer_one_refuses_it(load, capsys):
    assert load(first=7, second=6, names=("2026q1", "2026q2")) == 2
    assert "2026q2 would rank below 2026q1" in capsys.readouterr().err
    assert not (load.logs / "chain.log").exists()


def test_a_load_whose_captures_are_sound_begins(load):
    assert load() == 0
    assert "load begins" in (load.logs / "chain.log").read_text()


def test_a_folder_with_no_receipts_refuses_it_by_name(load, tmp_path, capsys):
    (tmp_path / "two/receipts.jsonl").unlink()
    assert load() == 2
    assert "two: its receipts cannot be read" in capsys.readouterr().err


def test_a_record_of_past_reads_cut_short_is_made_again(load):
    (load.logs / "captures-read.json").write_text("{")
    assert load() == 0


@pytest.fixture
def read(monkeypatch):
    """The folders the check reads, each with the source it reads them for."""
    seen = []
    checked(monkeypatch, capture_reads, "refused", lambda source, folder: seen.append((source, folder.name)) or [])
    monkeypatch.setattr(load_jobs, "ProcessPoolExecutor", ThreadPoolExecutor)  # the replacement above does not reach another process
    return seen


def test_a_day_read_once_is_not_read_again_and_a_new_one_is(load, read):
    assert load() == 0
    read.clear()
    assert load() == 0 and read == []
    load.write("two", BROKEN)  # another receipts file: another capture
    load()
    assert read == [("sec.thirteenf.securities", "two")]


def test_another_loader_version_reads_a_day_again(load, read, monkeypatch):
    """A version may refuse what the one before it read."""
    load()
    read.clear()
    checked(monkeypatch, readiness, "image_commit", lambda repo: "another")
    load()
    assert sorted(folder for _, folder in read) == ["one", "two"]


def test_two_sources_that_share_a_folder_each_read_it(load, read):
    both = [{"name": source, "source": source, "deliveries": [{"delivery": "one", "capture": "one", "revision": 1}]}
            for source in ("sec.thirteenf.filings", "sec.thirteenf.securities")]
    assert load_jobs.unreadable(both) == []
    assert read == [("sec.thirteenf.filings", "one"), ("sec.thirteenf.securities", "one")]


def test_a_check_cut_short_keeps_the_folders_it_read(load, read, monkeypatch):
    def cut(source, folder):
        if folder.name == "two":
            raise KeyboardInterrupt
        return []
    checked(monkeypatch, capture_reads, "refused", cut)
    with pytest.raises(KeyboardInterrupt):
        load()
    checked(monkeypatch, capture_reads, "refused", lambda source, folder: read.append((source, folder.name)) or [])
    assert load() == 0
    assert read == [("sec.thirteenf.securities", "two")]
