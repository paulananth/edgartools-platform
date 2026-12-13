"""The rules check passes on an install with no source: the platform's rules folder with no ark's pipeline, and an
empty sources folder."""

import shutil
from pathlib import Path

from edgar_warehouse.rules import files

RULES = Path(__file__).resolve().parents[2] / "rules"
SOURCE_LISTS = ("load-jobs.yaml", "source-sequence.yaml")  # each lists sources by name
ARK_PIPELINES = "pipelines"  # each pipeline reads a source, so it is an ark's


def test_the_rules_check_passes_with_no_source(tmp_path):
    rules = tmp_path / "rules"
    shutil.copytree(RULES, rules, ignore=shutil.ignore_patterns(*SOURCE_LISTS, ARK_PIPELINES))
    (tmp_path / "sources").mkdir()

    results = files.check(None, rules)

    assert results, "the platform's own rules are checked"
    assert not [name for name in results if name.startswith(("source:", "pipeline:"))]
    assert set(results.values()) == {"ok"}
