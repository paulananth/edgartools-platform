"""What a code set is lives in RDM: a rebuild from the published files records it, and the feed into AutoOntology reads it
from there."""

import hashlib
import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def loaded(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem.replace("-", "_"), ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Rebuilt:
    """An empty RDM that keeps what was drafted and publishes the repository's own bytes."""

    def __init__(self, published):
        self.published, self.drafted = published, {}

    def code_sets(self):
        return []

    def draft(self, code_set, version, codes, **rest):
        self.drafted[code_set["code_set"]] = code_set

    def approve(self, *args, **kwargs):
        pass

    def publish(self, code_set, version, out):
        folder = out / code_set / version
        folder.mkdir(parents=True)
        shutil.copy(self.published / code_set / version / "canonical.jsonl", folder)
        return {"sha256": hashlib.sha256((folder / "canonical.jsonl").read_bytes()).hexdigest()}


def test_a_rebuild_records_what_every_published_code_set_is_and_reports_each(monkeypatch):
    reload = loaded("scripts/dev/reload_rdm.py")
    store, reported = Rebuilt(reload.PUBLISHED), []
    monkeypatch.setattr(reload, "held", lambda rdm, code_set, version, pin: False)
    monkeypatch.setattr(reload, "RDM", lambda engine: store)
    monkeypatch.setattr(reload, "store_engine", lambda name: None)
    monkeypatch.setattr(reload, "progress", lambda run: lambda what, state: reported.append((what, state)))

    assert reload.main(progress_run_id="invented-run") == 0

    published = {folder.name for folder in reload.PUBLISHED.iterdir() if folder.is_dir()}
    assert set(store.drafted) == published
    assert all(each["definition"].strip() and each["authority"].strip() for each in store.drafted.values())
    assert {what for what, state in reported if state == "completed"} == published


def test_a_rebuild_that_stops_reports_the_code_set_it_stopped_at(monkeypatch):
    reload = loaded("scripts/dev/reload_rdm.py")

    class Refusing(Rebuilt):
        def draft(self, code_set, version, codes, **rest):
            raise RuntimeError("invented refusal")

    reported = []
    monkeypatch.setattr(reload, "held", lambda rdm, code_set, version, pin: False)
    monkeypatch.setattr(reload, "RDM", lambda engine: Refusing(reload.PUBLISHED))
    monkeypatch.setattr(reload, "store_engine", lambda name: None)
    monkeypatch.setattr(reload, "progress", lambda run: lambda what, state: reported.append((what, state)))

    with pytest.raises(RuntimeError):
        reload.main(progress_run_id="invented-run")

    assert reported == [(reload.ORDER[0], "running"), (reload.ORDER[0], "failed")]


def test_a_rerun_over_a_half_loaded_code_set_stops_and_does_not_report_it_restored(monkeypatch):
    reload = loaded("scripts/dev/reload_rdm.py")

    class Drafted(Rebuilt):
        def version(self, code_set, version):
            return {"status": "approved", "sha256": "0" * 64}

    reported = []
    monkeypatch.setattr(reload, "RDM", lambda engine: Drafted(reload.PUBLISHED))
    monkeypatch.setattr(reload, "store_engine", lambda name: None)
    monkeypatch.setattr(reload, "progress", lambda run: lambda what, state: reported.append((what, state)))

    with pytest.raises(reload.Blocked, match="not published as its pin"):
        reload.main(progress_run_id="invented-run")

    assert reported == [(reload.ORDER[0], "running"), (reload.ORDER[0], "failed")]


def test_the_feed_describes_a_reference_view_from_what_rdm_holds():
    feed = loaded("skills/auto-ontology/scripts/catalog-feed.py")
    views = [{"name": "ref_invented", "code_set": "invented", "columns": ["code", "label"]}]
    held = {"invented": {"name": "invented venues", "definition": "Each invented venue.", "authority": "Invented body"}}
    datasets = feed.reference_datasets(views, held, {"code": "The code as values carry it.", "label": "Its name."})
    model = {"data_layer": {"databases": [{"schemas": [{"name": "reference", "tables": [
        {"id": "t", "name": "ref_invented", "description": None,
         "columns": [{"id": "c", "name": "code", "description": None}]}]}]}]}, "semantic_layer": {"terms": []}}
    _, patches, report = feed.overlay(model, datasets, "reference")
    said = {patch["node_id"]: patch["description"] for patch in patches}
    assert "Each invented venue." in said["t"] and "Invented body" in said["t"]
    assert said["c"] == "The code as values carry it."
    assert report["not_imported"] == []


def test_the_feed_refuses_a_code_set_rdm_does_not_describe():
    feed = loaded("skills/auto-ontology/scripts/catalog-feed.py")
    views = [{"name": "ref_invented", "code_set": "invented", "columns": ["code"]}]
    with pytest.raises(SystemExit, match="invented"):
        feed.reference_datasets(views, {"invented": {"name": "invented", "definition": "", "authority": ""}}, {"code": "x"})
