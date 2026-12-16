"""`rules catalog publish` and `check` refuse a rules folder with no installed ark, before any request."""
import argparse
import json

import pytest

from bezalel import ark
from bezalel.rules import cli, files


def _run(root, action, capsys, monkeypatch):
    monkeypatch.setenv("OPENMETADATA_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("OPENMETADATA_TOKEN", "invented")
    code = cli._catalog(argparse.Namespace(root=str(root), action=action, results=None, bookkeeping_run=None,
                                           draft_terms=False))
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("action", ["publish", "check"])
def test_a_core_only_folder_is_refused_naming_the_assembled_one(action, capsys, monkeypatch):
    core = files.CHECKOUT / "rules"
    assert not (core / ark.RECORD).exists()  # the core's own folder, with no ark installed

    code, report = _run(core, action, capsys, monkeypatch)

    assert code == 2 and report["failed_stage"] == "root"
    assert report["publish"] == {"status": "not_run"} and "install/rules" in report["summary"]


@pytest.mark.parametrize("action", ["publish", "check"])
def test_the_assembled_folder_goes_on_to_reach_the_catalog(action, capsys, monkeypatch):
    code, report = _run(files.INSTALL / "rules", action, capsys, monkeypatch)

    assert report["failed_stage"] != "root"
