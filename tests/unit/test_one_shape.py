"""Every load target has one shape, and it expands to the steps the engine runs."""
from functools import lru_cache

import pytest

from edgar_warehouse.mdm import changed_files
from edgar_warehouse.rules import files, shape

SOURCES = sorted(path.parent.name for path in (files.sources_root()).glob("*/source.yaml"))


@lru_cache(maxsize=None)
def targets():
    return {f"{name}/{target}": body for name in SOURCES
            for target, body in (files.source(name).get("bookkeeping", {}).get("targets") or {}).items()}


def written(name):
    """A target's steps as the engine runs them: what the rules say, without how they are held in the file."""
    return {key: value for key, value in targets()[name].items() if key not in changed_files.HOW_HELD}


@pytest.mark.parametrize("name", sorted(targets()))
def test_a_target_expands_to_steps_that_wait_only_for_steps_of_its_own_and_end_in_one_record(name):
    steps = written(name)["steps"]
    names = [step["name"] for step in steps]
    assert len(names) == len(set(names))
    for position, step in enumerate(steps):
        assert set(step.get("requires") or []) <= set(names[:position]), step["name"]  # waits only for an earlier step
    waited = {wait for step in steps for wait in step.get("requires") or []}
    assert [step["name"] for step in steps if step["name"] not in waited] == [steps[-1]["name"]]  # one last step: the record
    assert steps[-1]["operation"] in ("journal.record", "artifact.copy", "provider.capture")


def test_every_target_but_a_provider_capture_is_at_grain_run():
    by_the_unit = {name for name, body in targets().items() if body.get("grain") != "run"}
    providers = {name for name, body in targets().items() if body["steps"][0]["operation"] == "provider.capture"}
    assert by_the_unit == providers == {"sec.prospectus/capture", "sec.registration/capture"}


@pytest.mark.parametrize("name", sorted(targets()))
def test_the_rules_version_holds_the_steps_not_how_they_are_written(name):
    # The processing identity is taken from this: a target written in the one shape must not load its files again.
    source, target = name.split("/")
    assert changed_files.source_rules(source)["source.yaml"]["bookkeeping"]["targets"][target] == written(name)


def test_a_target_says_extract_master_and_silver_and_gets_every_step():
    target = shape.expand({
        "extract": {"dates": {"read": "dates.yaml", "units": {"each": "file"}},
                    "read": {"read": "fields.yaml", "files": "*.json", "lookups": {"filed": {"from": "dates", "table": "t"}}},
                    "joined": {"combine": "join.yaml", "readings": {"a": {"step": "read"}, "d": {"all": "dates"}}},
                    "record": "record.yaml"},
        "master": {"keys": {"table": "t", "dataset": "invented.v1"}},
        "silver": [{"name": "land_a", "land": {"table": "a", "silver": "a"}, "requires": ["read", "merge"]},
                   {"name": "land_b", "land": {"table": "b", "silver": "b"}, "requires": ["read", "merge"]}]})

    steps = target["steps"]
    assert [(s["name"], s["operation"], s["requires"]) for s in steps] == [
        ("dates", "source.read", []),
        ("read", "source.read", ["dates"]),                 # it waits for the pass its lookup reads
        ("joined", "source.combine", ["read", "dates"]),    # and a join for the passes it joins, in its order
        ("record", "source.read", ["joined"]),              # a rules file alone reads the pass before it
        ("prepare", "mdm.prepare", ["record"]), ("merge", "mastering.merge", ["prepare"]),
        ("land_a", "silver.land", ["read", "merge"]), ("land_b", "silver.land", ["read", "merge"]),
        ("processed", "journal.record", ["land_a", "land_b"])]  # the record waits for every step nothing waits for
    assert steps[0]["input"] == {"contract": "dates.yaml"} and steps[0]["units"] == {"each": "file"}
    assert steps[3]["input"] == {"contract": "record.yaml", "pieces": {"step": "joined"}}
    assert steps[4]["input"]["readings"] == {"record": {"all": "record"}}  # mastering reads the last pass whole
    assert steps[5] == {"name": "merge", "operation": "mastering.merge", "requires": ["prepare"], "key": "{batch_id}",
                        "leases": ["mdm:consumer:{consumer}"], "checks": ["input.hash", "output.receipt", "mdm.committed", "mdm.quality.evidence.v1"]}
    assert steps[6]["leases"] == ["silver:{silver}:{unit}"]  # a landing unit leases its own part: units land side by side
    assert target["checks"] == ["manifest.hash", "work.accounting", "journal.delivered"]


def test_mastering_reads_what_it_names():
    steps = shape.expand({"extract": {"main": {"read": None}, "joined": {"combine": "j.yaml", "readings": {"m": {"step": "main"}}}},
                          "master": {"keys": {}, "readings": {"combined": {"all": "joined"}}}})["steps"]
    assert steps[2]["input"]["readings"] == {"combined": {"all": "joined"}}


def test_a_silver_only_target_masters_nothing():
    steps = shape.expand({"extract": {"read": {"read": None}},
                          "silver": [{"name": "land", "land": {"table": "t", "silver": "t"}},
                                     {"name": "built", "derive": {"build": "b", "silver": "s", "reads": "t"}}]})["steps"]
    assert [(s["name"], s["requires"]) for s in steps] == [
        ("read", []), ("land", ["read"]), ("built", ["land"]), ("processed", ["built"])]
    assert "input" not in steps[0]


@pytest.mark.parametrize("target", [
    {"extract": {"read": {"read": None}}, "steps": []},                          # both ways of writing a target
    {"extract": {}},                                                               # nothing extracted
    {"extract": [{"name": "read", "read": None}]},                                # a list, not passes by name
    {"extract": {"read": {}}},                                                    # neither read nor combine
    {"extract": {"read": {"read": None, "combine": None}}},                      # both
    {"extract": {"read": "record.yaml"}},                                         # a rules file alone, with no pass before it
    {"extract": {"a": {"read": None}, "b": {"read": None, "requires": ["a"]}}},  # a wait written by hand
    {"extract": {"read": {"read": None}}, "master": {"readings": {}}},           # no keys
    {"extract": {"read": {"read": None}}, "silver": [{"name": "x", "land": {}, "extra": 1}]},
])
def test_a_target_outside_the_shape_is_refused(target):
    with pytest.raises(shape.ShapeError):
        shape.expand(target)


def rules_folder(tmp_path, **documents):
    folder = tmp_path / "invented.source"
    folder.mkdir()
    for name, body in documents.items():
        (folder / f"{name.replace('_', '-')}.yaml").write_text(files.dumps(body))
    return folder


def test_a_target_names_its_last_rules_file_and_the_passes_follow(tmp_path):
    folder = rules_folder(
        tmp_path,
        source={"pass": {"name": "rows", "files": "*.json", "units": {"each": "file"},
                         "lookups": {"filed": {"from": "dates.yaml", "table": "t"}}}},
        dates={"pass": {"units": {"each": "file"}}},
        row_counts={"pass": {"readings": {"rows": {"all": "source.yaml"}}}},
        join={"pass": {"name": "joined", "readings": {"counts": {"step": "row-counts.yaml"}, "rows": {"all": "source.yaml"}}}},
        record={"pass": {"pieces": {"step": "join.yaml"}}})

    steps = shape.expand({"extract": "record.yaml", "master": {"keys": {"table": "t", "dataset": "invented.v1"}}}, folder)["steps"]

    assert [(s["name"], s["operation"], s["requires"]) for s in steps] == [
        ("dates", "source.read", []),                           # each pass after the passes it reads
        ("rows", "source.read", ["dates"]),                     # the source's own file: named by its block
        ("row_counts", "source.combine", ["rows"]),             # a pass is named after its file
        ("joined", "source.combine", ["row_counts", "rows"]),
        ("record", "source.read", ["joined"]),
        ("prepare", "mdm.prepare", ["record"]), ("merge", "mastering.merge", ["prepare"]),
        ("processed", "journal.record", ["merge"])]
    assert steps[1]["input"] == {"files": "*.json", "lookups": {"filed": {"from": "dates", "table": "t"}}}  # no contract: its own file
    assert steps[3]["input"] == {"contract": "join.yaml", "readings": {"counts": {"step": "row_counts"}, "rows": {"all": "rows"}}}
    assert steps[4]["input"] == {"contract": "record.yaml", "pieces": {"step": "joined"}}


def test_a_target_gives_its_last_rules_file_its_own_context(tmp_path):
    folder = rules_folder(tmp_path, source={"pass": {"name": "rows", "units": {"each": "file"}}},
                          record={"pass": {"pieces": {"step": "source.yaml"}, "context": {"batch": "first", "period": {"fact": "period"}}}})
    master = {"keys": {"table": "t", "dataset": "invented.v1"}}

    first = shape.expand({"extract": "record.yaml", "master": master}, folder)["steps"]
    other = shape.expand({"extract": [{"file": "record.yaml", "context": {"batch": "other"}}], "master": master}, folder)["steps"]

    assert [step["name"] for step in other] == [step["name"] for step in first] == ["rows", "record", "prepare", "merge", "processed"]
    assert first[1]["input"]["context"] == {"batch": "first", "period": {"fact": "period"}}
    assert other[1]["input"]["context"] == {"batch": "other", "period": {"fact": "period"}}  # the rest as the file states it
    with pytest.raises(shape.ShapeError, match="its last rules file"):
        shape.expand({"extract": [{"file": "record.yaml"}], "master": master}, folder)


def test_a_rules_file_with_no_pass_block_is_refused(tmp_path):
    folder = rules_folder(tmp_path, record={"pass": {"pieces": {"step": "join.yaml"}}}, join={"combine": {}})
    with pytest.raises(shape.ShapeError, match="join.yaml has no `pass` block"):
        shape.expand({"extract": "record.yaml"}, folder)


def test_a_pass_names_the_rules_file_it_reads_not_a_pass(tmp_path):
    folder = rules_folder(tmp_path, record={"pass": {"pieces": {"step": "joined"}}})
    with pytest.raises(shape.ShapeError, match="names the rules file it reads"):
        shape.expand({"extract": "record.yaml"}, folder)


def test_the_engine_reads_a_rules_file_without_its_pass_block(tmp_path):
    folder = rules_folder(tmp_path, record={"pass": {"pieces": {"step": "join.yaml"}}, "read": {"format": "json"}})
    assert files.contract(folder / "record.yaml") == {"read": {"format": "json"}}


@pytest.mark.parametrize("kind, operation", [("copy", "artifact.copy"), ("provider", "provider.capture")])
def test_a_capture_target_is_its_one_step(kind, operation):
    target = shape.expand({"capture": kind, "lease_seconds": 300}, provider="invented")
    assert [(s["name"], s["operation"]) for s in target["steps"]] == [("capture", operation)]
    assert target["lease_seconds"] == 300 and target["checks"] == ["manifest.hash", "work.accounting", "journal.delivered"]
    with pytest.raises(shape.ShapeError):
        shape.expand({"capture": "other"})


def test_a_provider_capture_runs_by_the_unit_holding_the_providers_lease():
    with pytest.raises(shape.ShapeError, match="shared lease"):
        shape.expand({"capture": "provider", "grain": "run"})
    assert shape.expand({"capture": "copy", "grain": "run"})["steps"][0]["operation"] == "artifact.copy"


def test_a_second_pass_over_recorded_files_has_no_record_step():
    target = shape.expand({"extract": {"record": {"read": "record.yaml"}},
                           "master": {"keys": {}}, "record": False})
    assert [s["name"] for s in target["steps"]] == ["record", "prepare", "merge"]
    assert target["checks"] == ["manifest.hash", "work.accounting"]


def test_a_target_that_lists_its_steps_is_left_as_it_is():
    target = {"steps": [{"name": "capture"}], "checks": ["manifest.hash"]}
    assert shape.expand(target) is target


def _landing(tmp_path, mode):
    (tmp_path / "silver-t.yaml").write_text(f"table: t\nload_mode: {mode}\n")
    return shape.expand({"extract": {"read": {"read": None}},
                         "silver": [{"name": "land", "land": {"table": "t", "silver": "t"}}]}, tmp_path)["steps"][1]


def test_a_snapshot_table_cannot_be_landed(tmp_path):
    # A snapshot delivery deletes every row it lacks: units landing their own keys would erase each other.
    with pytest.raises(shape.ShapeError, match="snapshot table; derive it whole"):
        _landing(tmp_path, "snapshot")


@pytest.mark.parametrize("mode", ["upsert", "append"])
def test_any_other_table_is_landed_by_its_units(tmp_path, mode):
    assert _landing(tmp_path, mode)["leases"] == ["silver:{silver}:{unit}"]


def _copy_step(columns):
    return {"pass": {"pieces": {"step": "join.yaml"}}, "read": {"format": "json", "tables": {"t": {"each": "tables.t", "columns": columns}}}}


@pytest.mark.parametrize("columns", [{"record": {"value": {"path": "."}}},
                                     {"record": {"object": {"fields": {"key": {"value": {"path": "key"}}}}}}])
def test_a_step_that_only_copies_another_steps_rows_is_refused(tmp_path, columns):
    # The target takes the combine's rows as its records; a step copying them reads and writes every row again.
    folder = rules_folder(tmp_path, record=_copy_step(columns), join={"pass": {"readings": {}}, "combine": {}})
    with pytest.raises(shape.ShapeError, match="record.yaml only copies join.yaml's rows"):
        shape.expand({"extract": "record.yaml"}, folder)


def test_a_step_that_computes_from_another_steps_rows_is_kept(tmp_path):
    computed = {"currency": {"choose": {"condition": {"value": {"path": "one"}}, "then": {"value": {"path": "code"}},
                                        "else": {"const": {"value": None}}}}}
    folder = rules_folder(tmp_path, record=_copy_step(computed), join={"pass": {"readings": {}}, "combine": {}})
    assert [s["name"] for s in shape.expand({"extract": "record.yaml"}, folder)["steps"]][:2] == ["join", "record"]


def _keyed_landing(tmp_path, declared):
    folder = rules_folder(tmp_path, contract={"pass": {"name": "rows", "files": "*.json", "units": {"each": "file"}}, "read": {"format": "json", "tables": {"rows": {
        "each": ".", **({"key": declared} if declared is not None else {}),
        "columns": {"a": {"text": {"path": "a"}}, "b": {"text": {"path": "b"}}}}}}})
    (folder / "silver-t.yaml").write_text("table: t\nload_mode: append\nkey:\n- a\n- b\n")
    return shape.expand({"extract": "contract.yaml", "silver": [{"name": "land", "land": {"table": "rows", "silver": "t"}}]}, folder)


def test_a_landed_table_declares_its_silver_tables_key(tmp_path):
    # Source processing owns that each key appears once; silver applies by the same key (CONTEXT.md, Silver Landing).
    assert _keyed_landing(tmp_path, ["a", "b"])["steps"][-2]["name"] == "land"


@pytest.mark.parametrize("declared, refusal", [(None, "declares no key"), (["a"], r"declares key \['a'\], silver.t's key is \['a', 'b'\]")])
def test_a_landed_table_without_its_silver_key_is_refused(tmp_path, declared, refusal):
    with pytest.raises(shape.ShapeError, match=refusal):
        _keyed_landing(tmp_path, declared)
