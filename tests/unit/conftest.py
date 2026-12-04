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


EXAMPLE_SOURCES = {"sec.company": "example.registry", "sec.filing": "example.ledger"}


@pytest.fixture(scope="session")
def mini_rules(tmp_path_factory):
    """The committed rules (kinds and merging) with two invented example sources, a master feed and a silver-only feed: the
    catalog, mapping-document and coverage tests prove the generic walk over them, never a named committed source; each real
    source's files are checked by `rules check`, `rules mapdoc check` and `rules sequence check` when it is onboarded."""
    import re
    import shutil
    from edgar_warehouse.rules import files
    base = tmp_path_factory.mktemp("example")
    shutil.copytree(files.ROOT, base / "rules")
    providers = files.load(files.sources_root() / "providers.yaml")
    providers["sources"] = {new: providers["sources"][old] for old, new in EXAMPLE_SOURCES.items() if old in providers["sources"]}
    (base / "sources").mkdir()
    (base / "sources" / "providers.yaml").write_text(files.dumps(providers))
    if (files.sources_root() / "managed-mirror.yaml").exists():
        shutil.copy(files.sources_root() / "managed-mirror.yaml", base / "sources" / "managed-mirror.yaml")
    for old, new in EXAMPLE_SOURCES.items():
        target = base / "sources" / new
        shutil.copytree(files.sources_root() / old, target, ignore=shutil.ignore_patterns("MAPPING.xlsx", "profile.yaml"))
        for path in [*target.glob("*.yaml"), *(base / "rules" / "merge").rglob("*.yaml")]:
            path.write_text(re.sub(re.escape(old) + r"(?![\w-])", new, path.read_text()))
    return base / "rules"


@pytest.fixture
def use_mini_rules(mini_rules, monkeypatch):
    from edgar_warehouse.rules import files
    monkeypatch.setattr(files, "ROOT", mini_rules)
    return mini_rules
