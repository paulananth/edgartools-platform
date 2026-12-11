"""The rules files load as written."""

from __future__ import annotations

import pytest

from edgar_warehouse.mdm.store import canonical
from edgar_warehouse.rules import files


@pytest.mark.parametrize(
    "path",
    sorted(p.relative_to(files.ROOT).as_posix() for p in files.ROOT.rglob("*.yaml")),
)
def test_every_rules_file_round_trips_exactly(path):
    value = files.load(files.ROOT / path)
    assert canonical(files.loads(files.dumps(value))) == canonical(value)
