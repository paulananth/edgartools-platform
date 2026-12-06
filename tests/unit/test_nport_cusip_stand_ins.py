"""Every place the N-PORT source reads a CUSIP names the same stand-ins for none (the rules language has no shared list)."""
from pathlib import Path

import pytest
import yaml

SOURCE = Path(__file__).resolve().parents[2] / "sources" / "sec.nport.security"
STAND_INS = {"", "000000000", "999999999", "N/A"}


def null_if_lists(node, path=""):
    """Every `null_if` list in a rule file, with where it sits."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "null_if" and isinstance(value, list):
                yield path, value
            yield from null_if_lists(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from null_if_lists(value, f"{path}[{index}]")


@pytest.mark.parametrize("name", ["source.yaml", "holding.yaml"])
def test_every_cusip_read_nulls_all_four_stand_ins_for_none(name):
    lists = [(where, values) for where, values in null_if_lists(yaml.safe_load((SOURCE / name).read_text()))
             if "000000000" in values or "999999999" in values or "N/A" in values]
    assert lists  # the file reads a CUSIP
    assert [where for where, values in lists if set(values) != STAND_INS] == []
