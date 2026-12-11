"""measures.yaml refused when the rules are checked: each refusal the measures' spec declares, each shown by changing
one answer in a copy of the real file."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from edgar_warehouse.rules import files

SOURCE = Path(__file__).resolve().parents[2] / "sources" / "sec.company-facts"
PAIR = "a ratio or return of measures.yaml names its measure and two line items of financial-line-items or computed inputs"


def _checked(tmp_path, change) -> dict:
    folder = tmp_path / "sources" / SOURCE.name
    shutil.copytree(SOURCE, folder)
    body = files.load(folder / "measures.yaml")
    change(body)
    (folder / "measures.yaml").write_text(files.dumps(body))
    return files.check_builds([SOURCE.name], tmp_path / "rules")


def _ratio(body, measure) -> dict:
    return next(row for row in body["ratios"] if row["measure"] == measure)


def test_the_measures_as_they_stand_are_checked_ok(tmp_path):
    results = _checked(tmp_path, lambda body: None)
    assert results["silver:company_measure"] == "ok"
    assert results["silver:company_measure_input"] == "ok"


@pytest.mark.parametrize("change, refusal", [
    (lambda body: _ratio(body, "gross_margin").update(numerator="gross_proft"),
     PAIR + ': {"measure":"gross_margin","first":"gross_proft","second":"revenue"}'),
    (lambda body: _ratio(body, "gross_margin").pop("denominator"),
     PAIR + ': {"measure":"gross_margin","first":"gross_profit","second":null}'),
    (lambda body: body["returns"][0].update(balance="equity"),
     PAIR + ': {"measure":"roe","first":"net_income","second":"equity"}'),
    (lambda body: _ratio(body, "gross_margin").update(numerator="revenue"),
     'a ratio of measures.yaml divides two different line items: {"measure":"gross_margin"}'),
    (lambda body: body["growth_series"].append("revenu"),
     'measures.yaml\'s growth series are line items of financial-line-items or computed inputs: {"line_item":"revenu"}'),
    (lambda body: body["growth_windows"].append(0),
     'measures.yaml\'s growth windows are whole years above zero: {"window_years":0}'),
    (lambda body: body["not_for_financial_services"].append("revenue_cagr"),
     'a measure not meaningful for financial services is a ratio or a return of measures.yaml: {"measure":"revenue_cagr"}'),
    (lambda body: _ratio(body, "operating_margin").update(measure="Operating margin"),
     'a measure\'s name is lower-case words: a letter, then letters, digits and _, at most 60: {"measure":"Operating margin"}'),
    (lambda body: body["returns"][0].update(name="roe-1"),
     'a measure\'s name is lower-case words: a letter, then letters, digits and _, at most 60: {"measure":"roe-1"}'),
    (lambda body: body.update(version="first build!"),
     'measures.yaml\'s version is plain words: {"version":"first build!"}'),
    (lambda body: body["ratios"].append({"measure": "roe_average", "numerator": "net_income", "denominator": "assets"}),
     'measures.yaml names each measure once: {"measure":"roe_average"}'),
])
def test_each_refusal_of_the_measures_is_named_by_the_rules_check(tmp_path, change, refusal):
    result = _checked(tmp_path, change)["silver:company_measure"]
    assert result.startswith("refused (Blocked): ") and refusal in result


@pytest.mark.parametrize("change, refusal", [
    (lambda body: body["growth_windows"].append(2.5), "Value growth_window: 2.5 is not a whole number"),
    (lambda body: body["growth_windows"].append(True), "Value growth_window: true is not a whole number"),
    (lambda body: _ratio(body, "gross_margin").update(measure=5), "Value ratio_def: 5 is not text"),
    (lambda body: body.update(version=1), "Value version: 1 is not text"),
])
def test_a_value_not_of_its_column_type_is_refused_by_the_check(tmp_path, change, refusal):
    result = _checked(tmp_path, change)["silver:company_measure"]
    assert result.startswith("refused (Blocked): ") and refusal in result
