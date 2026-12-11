"""line-items.yaml refused when the rules are checked: each refusal the line items' spec declares, and a key no table
of the map declares, each shown by changing one answer in a copy of the real file."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from edgar_warehouse.rules import files

SOURCE = Path(__file__).resolve().parents[2] / "sources" / "sec.company-facts"


def _checked(tmp_path, change) -> dict:
    folder = tmp_path / "sources" / SOURCE.name
    shutil.copytree(SOURCE, folder)
    body = files.load(folder / "line-items.yaml")
    change(body)
    (folder / "line-items.yaml").write_text(files.dumps(body))
    return files.check_builds([SOURCE.name], tmp_path / "rules")


def _row(rows: list[dict], **match) -> dict:
    return next(row for row in rows if all(row.get(k) == v for k, v in match.items()))


def test_the_map_as_it_stands_is_checked_ok(tmp_path):
    results = _checked(tmp_path, lambda body: None)
    assert results["silver:company_line_item"] == "ok"
    assert results["silver:company_line_item_input"] == "ok"


@pytest.mark.parametrize("change, refusal", [
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(line_item="revenu"),
     'line-items.yaml names a line item its periods do not hold: {"line_item":"revenu"}'),
    (lambda body: _row(body["entries"], line_item="revenue", taxonomy="us-gaap", position=2).update(position=7),
     "a line item's entries in a taxonomy hold positions 1, 2, ... in order, each once"),
    (lambda body: _row(body["entries"], flag="continuing operations").update(flag="continuing operation"),
     'a flag of an entry is one line-items.yaml\'s flags give a match type'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(as_of="report"),
     'only an instant line item takes it: {"line_item":"revenue","taxonomy":"us-gaap","position":1}'),
    (lambda body: body["terms"].append({"line_item": "revenue", "taxonomy": "us-gaap", "position": 5, "term": 9,
                                        "choice": 1, "line_item_ref": "net_income"}),
     'the build reads the line items in two passes: {"line_item":"gross_profit"'),
])
def test_each_refusal_of_the_map_is_named_by_the_rules_check(tmp_path, change, refusal):
    result = _checked(tmp_path, change)["silver:company_line_item"]
    assert result.startswith("refused (Blocked): ") and refusal in result


def test_a_key_no_table_of_the_map_declares_is_refused(tmp_path):
    # A misspelled key would reach the build as an empty value. The file's own words stay out of the check's result.
    def misspell(body):
        row = _row(body["entries"], line_item="revenue", position=1)
        row["concpt"] = row.pop("concept")

    result = _checked(tmp_path, misspell)["silver:silver-company-line-item.yaml"]
    assert result.startswith("refused (Blocked): ")
