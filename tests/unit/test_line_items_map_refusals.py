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


def _terms_to_refs(body):
    """net_income's us-gaap difference reads two line items and no fact."""
    for row in body["terms"]:
        if (row["line_item"], row["taxonomy"], row["position"]) == ("net_income", "us-gaap", 2):
            row.pop("concept")
            row["line_item_ref"] = "revenue" if row["term"] == 1 else "cash"


@pytest.mark.parametrize("change, refusal", [
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(concept="Revenues Total"),
     'a concept\'s name is a letter, then letters, digits and _, at most 200: '
     '{"line_item":"revenue","taxonomy":"us-gaap","position":1,"concept":"Revenues Total"}'),
    (lambda body: _row(body["terms"], line_item="revenue", term=1).update(concept="1Sales"),
     'a concept\'s name is a letter, then letters, digits and _, at most 200: '
     '{"line_item":"revenue","taxonomy":"us-gaap","position":5,"concept":"1Sales"}'),
    (lambda body: _row(body["flags"], flag="includes NCI").update(flag="includes NCI!"),
     'a flag or a kind of line-items.yaml is plain words: {"flag":"includes NCI!"}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=6).update(kind="bank; other"),
     'a flag or a kind of line-items.yaml is plain words: {"flag":"bank; other"}'),
    (lambda body: _row(body["entries"], flag="continuing operations").update(flag="continuing operations!"),
     'a flag or a kind of line-items.yaml is plain words: {"flag":"continuing operations!"}'),
    (lambda body: _row(body["computed_entries"], line_item="revenue").update(flag="sum?"),
     'a flag or a kind of line-items.yaml is plain words: {"flag":"sum?"}'),
    (lambda body: body["larger_total_check"][0].update(flag="revenue check!"),
     'a flag or a kind of line-items.yaml is plain words: {"flag":"revenue check!"}'),
    (lambda body: body.update(version="cover shares?"),
     'line-items.yaml\'s version is plain words: {"version":"cover shares?"}'),
    (lambda body: body["flags"].append({"match": "narrow"}),
     'a row of line-items.yaml\'s flags or larger_total_check names its flag: {"list":"flags"}'),
    (lambda body: body["larger_total_check"][0].pop("flag"),
     'a row of line-items.yaml\'s flags or larger_total_check names its flag: {"list":"larger_total_check"}'),
    (lambda body: body["flags"].append({"flag": "includes NCI", "match": "narrow"}),
     'line-items.yaml\'s flags name each flag once: {"flag":"includes NCI"}'),
    (lambda body: _row(body["flags"], flag="includes NCI").update(match="wide"),
     'a flag\'s match is broad, narrow or close: {"flag":"includes NCI","match":"wide"}'),
    (lambda body: body["larger_total_check"].append({"line_item": "revenue", "flag": "another check"}),
     'line-items.yaml\'s larger_total_check names each line item once: {"line_item":"revenue"}'),
    (lambda body: body.update(split_places=31), 'split_places is a whole number of decimal places, 0 to 30: {"split_places":31}'),
    (lambda body: body.update(split_places=-1), 'split_places is a whole number of decimal places, 0 to 30: {"split_places":-1}'),
    (lambda body: _row(body["computed_entries"], line_item="revenue").update(computed="product"),
     'a computed entry is a sum or a difference of terms: {"line_item":"revenue","taxonomy":"us-gaap","position":5}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=6).update(flag="includes NCI"),
     'an entry carries a flag or a kind, not both: {"line_item":"revenue","taxonomy":"us-gaap","position":6}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(as_of="later"),
     'an entry\'s as_of is period or report: {"line_item":"revenue","taxonomy":"us-gaap","position":1}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).pop("concept"),
     'an entry names its concept: {"line_item":"revenue","taxonomy":"us-gaap","position":1}'),
    (lambda body: _row(body["entries"], line_item="revenue", position=1).update(concept_taxonomy="srt"),
     'a concept is its list\'s own taxonomy\'s, or dei\'s (a cover-page concept): '
     '{"line_item":"revenue","taxonomy":"us-gaap","position":1,"concept_taxonomy":"srt"}'),
    (lambda body: _row(body["terms"], line_item="revenue", term=1).update(concept_taxonomy="ifrs-full"),
     'a concept is its list\'s own taxonomy\'s, or dei\'s (a cover-page concept): '
     '{"line_item":"revenue","taxonomy":"us-gaap","position":5,"concept_taxonomy":"ifrs-full"}'),
    (lambda body: body.update(terms=[r for r in body["terms"] if r["line_item"] != "revenue"]),
     'a computed entry numbers its terms 1, 2, ...: {"line_item":"revenue","taxonomy":"us-gaap","position":5}'),
    (lambda body: _row(body["terms"], line_item="revenue", term=2).update(term=3),
     'a computed entry numbers its terms 1, 2, ...: {"line_item":"revenue","taxonomy":"us-gaap","position":5}'),
    (lambda body: _row(body["terms"], line_item="gross_profit", taxonomy="us-gaap", term=2, choice=2).update(choice=3),
     'a term numbers its choices 1, 2, ...: {"line_item":"gross_profit","taxonomy":"us-gaap","position":2,"term":2}'),
    (lambda body: _row(body["terms"], line_item="total_debt", taxonomy="us-gaap", position=1, term=2, choice=2)
     .update(optional=False),
     'a term is optional on every choice or none: {"line_item":"total_debt","taxonomy":"us-gaap","position":1,"term":2}'),
    (lambda body: _row(body["terms"], line_item="gross_profit", taxonomy="us-gaap", term=1).update(concept="Revenues"),
     'a term reads one line item, or concepts: {"line_item":"gross_profit","taxonomy":"us-gaap","position":2,"term":1}'),
    (lambda body: _row(body["terms"], line_item="revenue", term=1).pop("concept"),
     'a term\'s choice names a concept or a line item: {"line_item":"revenue","taxonomy":"us-gaap","position":5,"term":1}'),
    (lambda body: _row(body["terms"], line_item="revenue", term=1).update(optional=True),
     'a computed entry\'s first term is required: a sum of optional terms alone is never a value: '
     '{"line_item":"revenue","taxonomy":"us-gaap","position":5}'),
    (_terms_to_refs,
     'a computed entry reads at least one fact, whose filing it names: {"line_item":"net_income","taxonomy":"us-gaap","position":2}'),
    (lambda body: body["terms"].append({"line_item": "revenue", "taxonomy": "us-gaap", "position": 1, "term": 1,
                                        "choice": 1, "concept": "Revenues"}),
     'a term belongs to a computed entry: {"line_item":"revenue","taxonomy":"us-gaap","position":1}'),
])
def test_each_check_of_the_map_is_a_refusal_of_its_spec(tmp_path, change, refusal):
    result = _checked(tmp_path, change)["silver:company_line_item"]
    assert result.startswith("refused (Blocked): ") and refusal in result
