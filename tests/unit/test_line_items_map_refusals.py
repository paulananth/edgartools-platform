"""line-items.yaml refused when the rules are checked: each refusal the line items' spec declares, and a key no table
of the map declares, each shown by changing one answer in a copy of the real file."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.rules import files
from edgar_warehouse.silver_writer.cli import spec_file

SOURCE = Path(__file__).resolve().parents[2] / "sources" / "sec.company-facts"
PERIODS_REFUSAL = "line-items.yaml's periods are financial-line-items' line items, each with its period, and no other"
ROW_REFUSAL = "a row of line-items.yaml names a line item, its taxonomy (us-gaap or ifrs-full) and its position"


def _changed(tmp_path, change) -> Path:
    folder = tmp_path / "sources" / SOURCE.name
    shutil.copytree(SOURCE, folder)
    body = files.load(folder / "line-items.yaml")
    change(body)
    (folder / "line-items.yaml").write_text(files.dumps(body))
    return folder


def _checked(tmp_path, change) -> dict:
    _changed(tmp_path, change)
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
    (lambda body: _row(body["computed_entries"], line_item="revenue", taxonomy="us-gaap").update(position=4),
     "a line item's entries in a taxonomy hold positions 1, 2, ... in order, each once"),
    (lambda body: _row(body["periods"], line_item="revenue").update(period="instant"),
     PERIODS_REFUSAL + ': {"line_item":"revenue","period":"instant"}'),
    (lambda body: body["periods"].remove(_row(body["periods"], line_item="eps_diluted")),
     PERIODS_REFUSAL + ': {"line_item":"eps_diluted","period":"duration"}'),
    (lambda body: body["periods"].append({"line_item": "goodwill", "period": "instant"}),
     PERIODS_REFUSAL + ': {"line_item":"goodwill","period":"instant"}'),
    (lambda body: body["periods"].append({"line_item": "revenue", "period": "duration"}),
     'line-items.yaml\'s periods name each line item once: {"line_item":"revenue"}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(taxonomy="us-gap"),
     ROW_REFUSAL + ': {"line_item":"revenue","taxonomy":"us-gap","position":1}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).pop("position"), ROW_REFUSAL),
    (lambda body: _row(body["terms"], line_item="net_income", taxonomy="ifrs-full", term=2).pop("position"),
     ROW_REFUSAL),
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


def _misspell(body):
    row = _row(body["entries"], line_item="revenue", position=1)
    row["concpt"] = row.pop("concept")


def test_a_key_no_table_of_the_map_declares_is_refused_naming_it(tmp_path):
    # A misspelled key would reach the build as an empty value.
    folder = _changed(tmp_path, _misspell)
    with pytest.raises(Blocked, match="it names concpt"):
        spec_file(folder / "silver-company-line-item.yaml", None)


def test_the_rules_check_refuses_the_spec_of_a_map_with_a_misspelled_key(tmp_path):
    # The rules check shows a spec file's refusal by its kind and path alone, never the file's own words.
    results = _checked(tmp_path, _misspell)
    assert results["silver:silver-company-line-item.yaml"].startswith("refused (Blocked): ")
    assert "silver:company_line_item" not in results
