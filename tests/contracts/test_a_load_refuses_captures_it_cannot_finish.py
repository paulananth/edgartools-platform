"""Before its first step a load reads what it was not yet shown to read, and refuses with what to do; it never stops half way on it."""
import hashlib
import json

import pytest

import load_jobs

WHOLE, BROKEN = b"<informationTable></informationTable>", b"<informationTable>"


@pytest.fixture
def load(tmp_path, monkeypatch):
    """A load of two captured days; `write` puts a day's one table on disk."""
    logs = tmp_path / "logs"
    logs.mkdir()
    monkeypatch.setattr(load_jobs, "CAPTURES", str(tmp_path))
    monkeypatch.setattr(load_jobs, "LOGS", logs)

    def write(day, body):
        key = "cik=1/accession=a/information_table.xml"
        (tmp_path / day / key).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / day / key).write_bytes(body)
        (tmp_path / day / "receipts.jsonl").write_text(json.dumps({"key": key, "sha256": hashlib.sha256(body).hexdigest()}) + "\n")

    def begin(first=1, second=2, prerequisites=False):
        subpipeline = {"name": "holdings", "source": "sec.thirteenf.securities", "deliveries": [
            {"delivery": "one", "capture": "one", "revision": first}, {"delivery": "two", "capture": "two", "revision": second}]}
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


def test_a_load_whose_captures_are_sound_begins(load):
    assert load() == 0
    assert "load begins" in (load.logs / "chain.log").read_text()


def test_a_day_read_once_is_not_read_again_and_a_new_one_is(load, monkeypatch):
    assert load() == 0
    read = []
    import capture_reads

    monkeypatch.setattr(capture_reads, "refused", lambda source, folder: read.append(folder.name) or [])
    monkeypatch.setattr(load_jobs, "ProcessPoolExecutor", load_jobs.ThreadPoolExecutor)
    assert load() == 0 and read == []
    load.write("two", BROKEN)  # another receipts file: another capture
    load()
    assert read == ["two"]
