"""An index finds a silver table's rows and decides none of them: adding one leaves the source's rules version as it was,
while a change of the table itself moves it. Invented names only."""

import pytest
import yaml

from bezalel.mdm import changed_files
from bezalel.rules import files

SPEC = {"table": "visit", "columns": [{"name": "visit_id"}, {"name": "visited_on"}], "key": ["visit_id"]}


@pytest.fixture
def version(tmp_path, monkeypatch):
    folder = tmp_path / "visits"
    folder.mkdir()
    monkeypatch.setattr(files, "sources_root", lambda *_: tmp_path)

    def of(spec):
        (folder / "silver-visit.yaml").write_text(yaml.safe_dump(spec))
        return changed_files.source_rules("visits")
    return of


def test_an_added_index_leaves_the_rules_version_and_a_changed_key_moves_it(version):
    before = version(SPEC)
    assert version({**SPEC, "indexes": [["visited_on"]]}) == before
    assert version({**SPEC, "key": ["visited_on"]}) != before
