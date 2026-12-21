"""A document its provider filed broken is left out of the load by name of its content, with the reason, and the rest is loaded."""
import hashlib
import json

import pytest

from bezalel.rules import files, loading

BROKEN, WHOLE = b"<informationTable>", b"<informationTable></informationTable>"
KEYS = {"cik=1/accession=a/information_table.xml": BROKEN, "cik=2/accession=b/information_table.xml": WHOLE}


def digest(body):
    return hashlib.sha256(body).hexdigest()


@pytest.fixture
def capture(tmp_path):
    folder = tmp_path / "daily-20260203"
    for key, body in KEYS.items():
        (folder / key).parent.mkdir(parents=True)
        (folder / key).write_bytes(body)
    (folder / "receipts.jsonl").write_text("".join(json.dumps({"key": key, "sha256": digest(body)}) + "\n" for key, body in KEYS.items()))
    return folder


def loader(target="holdings", only=None):
    """A loader with no store: which documents a load takes needs none."""
    made = object.__new__(loading.Loader)
    made.source, made.target, made.only, made.lines = "a.source", target, only, []
    made.say = made.lines.append
    made.reading = {"execution": {"max_artifacts": 10},
                    "bookkeeping": {"targets": {target: {"steps": [{"input": {"files": "*accession=*/*"}}]}}}}
    return made


def stated(tmp_path, monkeypatch, text):
    (tmp_path / "sources/a.source").mkdir(parents=True)
    (tmp_path / "sources/a.source/inputs.yaml").write_text(text)
    monkeypatch.setattr(files, "sources_root", lambda root=None: tmp_path / "sources")


def test_the_broken_document_is_left_out_and_said_and_the_rest_is_loaded(tmp_path, monkeypatch, capture):
    stated(tmp_path, monkeypatch, f"inputs: {{}}\nset_aside:\n  {digest(BROKEN)}: its last closing tag is missing\n")
    made = loader()
    assert made.cut(capture) == [["cik=2/accession=b/information_table.xml"]]
    assert made.lines == ["Set aside: cik=1/accession=a/information_table.xml: its last closing tag is missing"]


def test_the_document_filed_again_whole_is_loaded(tmp_path, monkeypatch, capture):
    """The content is set aside, not the place it was filed."""
    stated(tmp_path, monkeypatch, f"inputs: {{}}\nset_aside:\n  {digest(b'another content')}: its last closing tag is missing\n")
    made = loader()
    assert made.cut(capture) == [sorted(KEYS)] and made.lines == []


@pytest.mark.parametrize("entry", ["not-a-digest: a reason", f"{'a' * 64}: ''"])
def test_a_document_is_set_aside_by_its_digest_and_a_reason(tmp_path, monkeypatch, capture, entry):
    stated(tmp_path, monkeypatch, f"inputs: {{}}\nset_aside:\n  {entry}\n")
    with pytest.raises(loading.RunStopped, match="set_aside"):
        loader().cut(capture)


def test_a_document_every_bundle_reads_is_left_out_too(tmp_path, monkeypatch, capture):
    stated(tmp_path, monkeypatch, f"inputs: {{}}\nset_aside:\n  {digest(BROKEN)}: its last closing tag is missing\n")
    made = loader()
    made.reading["bookkeeping"]["targets"]["holdings"]["steps"] = [{"input": {"files": "cik=2/*/*"}}, {"input": {"files": "cik=1/*/*", "always": True}}]
    assert made.cut(capture) == [["cik=2/accession=b/information_table.xml"]]
    assert len(made.lines) == 1


def test_a_set_aside_document_asked_for_by_name_gives_its_reason(tmp_path, monkeypatch, capture):
    stated(tmp_path, monkeypatch, f"inputs: {{}}\nset_aside:\n  {digest(BROKEN)}: its last closing tag is missing\n")
    with pytest.raises(loading.RunStopped, match="set aside: its last closing tag is missing"):
        loader(only={"cik=1/accession=a/information_table.xml"}).cut(capture)
