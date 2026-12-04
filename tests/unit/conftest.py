import os
import sys
from pathlib import Path

import pytest

# The load jobs list the captures folder as they are read: a test names its own, never this machine's.
os.environ["CAPTURES"] = "/nonexistent/unit-test-captures"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/data-operations/scripts"))
import capture_folders  # noqa: E402


@pytest.fixture(autouse=True)
def no_bucket(monkeypatch):
    """A unit test reaches no real bucket: one that resolves an `s3://` captures folder hands in its own fake."""
    def refused():
        raise AssertionError("a unit test listed a real S3 bucket: patch capture_folders.s3_client with a fake")
    monkeypatch.setattr(capture_folders, "s3_client", refused)


MINI_SOURCES = ("sec.company", "sec.filing", "gleif")


@pytest.fixture(scope="session")
def mini_rules(tmp_path_factory):
    """The committed rules with a few representative sources: the catalog, mapping-document and coverage tests prove the
    generic walk over kinds, merging and one source of each shape; each source's own files are checked by `rules check`."""
    import shutil
    from edgar_warehouse.rules import files
    base = tmp_path_factory.mktemp("mini")
    shutil.copytree(files.ROOT, base / "rules")
    for name in MINI_SOURCES:
        shutil.copytree(files.sources_root() / name, base / "sources" / name)
    providers = files.load(files.sources_root() / "providers.yaml")
    providers["sources"] = {name: entry for name, entry in providers["sources"].items() if name in MINI_SOURCES}
    (base / "sources" / "providers.yaml").write_text(files.dumps(providers))
    if (files.sources_root() / "managed-mirror.yaml").exists():
        shutil.copy(files.sources_root() / "managed-mirror.yaml", base / "sources" / "managed-mirror.yaml")
    return base / "rules"


@pytest.fixture
def use_mini_rules(mini_rules, monkeypatch):
    from edgar_warehouse.rules import files
    monkeypatch.setattr(files, "ROOT", mini_rules)
    return mini_rules
