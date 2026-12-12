"""A shared list is the core's file and one part per ark beside it, read together."""

import pytest

from edgar_warehouse.rules import files


def test_the_core_and_each_arks_part_are_read_together(tmp_path):
    (tmp_path / "jobs.yaml").write_text("version: 1\nstores: {data: {workers: 4}}\nsubpipelines: [{name: core-one}]\n")
    (tmp_path / "jobs.finance.yaml").write_text("subpipelines: [{name: finance-one}]\n")
    (tmp_path / "jobs.invented.yaml").write_text("version: 1\nstores: {other: {workers: 2}}\nsubpipelines: [{name: sec-one}]\n")

    body = files.combined(tmp_path / "jobs.yaml")

    assert body == {"version": 1, "stores": {"data": {"workers": 4}, "other": {"workers": 2}},
                    "subpipelines": [{"name": "core-one"}, {"name": "finance-one"}, {"name": "sec-one"}]}


def test_an_entry_two_parts_name_is_refused(tmp_path):
    (tmp_path / "providers.yaml").write_text("providers: {sec: {hosts: [a.example]}}\n")
    (tmp_path / "providers.invented.yaml").write_text("providers: {sec: {hosts: [b.example]}}\n")

    with pytest.raises(files.RulesFileError, match="names sec"):
        files.combined(tmp_path / "providers.yaml")


def test_a_setting_two_parts_give_differently_is_refused(tmp_path):
    (tmp_path / "jobs.yaml").write_text("version: 1\n")
    (tmp_path / "jobs.invented.yaml").write_text("version: 2\n")

    with pytest.raises(files.RulesFileError, match="version differs"):
        files.combined(tmp_path / "jobs.yaml")


def test_parts_without_the_cores_file_are_the_list_and_nothing_is_empty(tmp_path):
    (tmp_path / "words.invented.yaml").write_text("words: {sec: SEC}\n")

    assert files.combined(tmp_path / "words.yaml") == {"words": {"sec": "SEC"}}
    assert files.combined(tmp_path / "absent.yaml") == {}


def test_an_export_refuses_an_arks_part_of_a_section_the_policy_lacks(tmp_path):
    (tmp_path / "merge").mkdir()
    (tmp_path / "merge" / "reference-pins.invented.yaml").write_text("place-codes: {code_set: place-codes, version: 1}\n")

    with pytest.raises(files.RulesFileError, match="reference_pins absent from this version"):
        files.write_policy({"version": 1, "required_consumers": ["export"], "automatic_rules": []}, tmp_path)
