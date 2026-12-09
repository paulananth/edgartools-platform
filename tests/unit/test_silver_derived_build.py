"""A silver table built from other silver tables is declared in its spec (`build`): the spec checker refuses a build
that could read anything but its declared tables and values, and a spec file's values are read from the rules file it
names. Every name and number here is invented."""

from __future__ import annotations

import copy

import pytest

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.silver_writer import spec as specs
from edgar_warehouse.silver_writer.cli import spec_file

SPEC = {
    "table": "pair_total",
    "definition": "Each pair's total, scaled.",
    "grain": "one row per pair",
    "why": "An invented derived table.",
    "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                {"name": "total", "type": "DECIMAL(20,4)", "nullable": False}],
    "key": ["pair_key"],
    "links": [],
    "holds_no_master": True,
    "time": {"as_of": None, "as_at": "loaded_at", "event_time": None},
    "partition": [],
    "load_mode": "snapshot",
    "build": {
        "reads": ["pair_part"],
        "values": {
            "scale": {"type": "DECIMAL(10,4)", "value": "1.5"},
            "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"], ["b"]]},
        },
        "steps": [{"name": "summed", "sql": "SELECT pair_key, sum(amount) AS amount FROM {pair_part} GROUP BY pair_key"}],
        "select": "SELECT s.pair_key, s.amount * {scale} AS total FROM summed s JOIN {kept} k USING (pair_key)",
    },
}


def changed(**build) -> dict:
    spec = copy.deepcopy(SPEC)
    spec["build"].update(build)
    return spec


def test_a_spec_with_a_build_is_a_spec():
    assert specs.check(copy.deepcopy(SPEC))["build"]["reads"] == ["pair_part"]


@pytest.mark.parametrize("build, refusal", [
    ({"select": "SELECT * FROM {other}"}, "names {other}"),
    ({"select": "SELECT * FROM silver.pair_part"}, "names a table only as {"),
    ({"select": 'SELECT * FROM "silver"."pair_part"'}, "names a table only as {"),
    ({"steps": [{"name": "summed", "sql": "SELECT 1"}, {"name": "summed", "sql": "SELECT 2"}]}, "once"),
    ({"steps": [{"name": "summed", "sql": "SELECT 1; DROP TABLE x"}]}, "one statement"),
    ({"reads": ["pair_part", "unused"]}, "reads unused"),
    ({"reads": []}, "reads one or more"),
    ({"values": {"scale": {"type": "NOT A TYPE", "value": "1"}}}, "No silver type"),
    ({"values": {"kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a", "extra"]]}}}, "one cell a column"),
    ({"values": {"kept": {"from": {"file": "kept.yaml", "at": "kept"}, "columns": []}}}, "read from its file"),
    ({"values": {"scale": {"type": "DECIMAL(10,4)", "value": 1.5}}}, "exact decimal"),
])
def test_a_build_that_could_read_beyond_its_declaration_is_refused(build, refusal):
    with pytest.raises(Blocked, match=refusal):
        specs.check(changed(**build))


def test_a_lookup_takes_its_keys_from_a_table_the_build_reads():
    spec = changed(lookups={"owner": {"source_code": "invented.v1", "fields": ["region"],
                                      "keys": {"table": "elsewhere", "column": "pair_key"}}})
    with pytest.raises(Blocked, match="keys from a table the build reads"):
        specs.check(spec)


def test_a_spec_file_reads_its_values_from_the_rules_file_it_names(tmp_path):
    (tmp_path / "kept.yaml").write_text("kept:\n- [a]\n- [c]\nscale: '2.5'\n")
    spec = changed(values={"scale": {"type": "DECIMAL(10,4)", "from": {"file": "kept.yaml", "at": "scale"}},
                           "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}],
                                    "from": {"file": "kept.yaml", "at": "kept"}}})
    path = tmp_path / "silver-pair-total.yaml"
    from edgar_warehouse.rules import files

    path.write_text(files.dumps(spec))
    values = spec_file(path, None)["build"]["values"]
    assert values == {"scale": {"type": "DECIMAL(10,4)", "value": "2.5"},
                      "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"], ["c"]]}}
    specs.check(spec_file(path, None))
