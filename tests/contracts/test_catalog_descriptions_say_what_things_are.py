"""A column that holds an identifier or a code says what that identifier or code set is; invented rules."""
from bezalel.rules import catalog


def test_identifier_words_come_from_the_identifier_rules_file(tmp_path):
    folder = tmp_path / "identifiers"
    folder.mkdir()
    (folder / "sec_ab.yaml").write_text('identifier: sec_ab\nversion: 1\ndescription: "Two letters and four digits."\n')
    (folder / "xy.yaml").write_text('identifier: xy\nversion: 1\ndescription: "Nine digits."\n')

    words = catalog._identifier_words(tmp_path)

    assert words["sec_ab"] == "Two letters and four digits."
    assert words["ab"] == "Two letters and four digits."  # the short name a dataset uses
    assert words["xy"] == "Nine digits."


def test_a_dataset_column_for_an_identifier_carries_its_words():
    contract = {"adapter": {"identifiers": {"xy": "record.xy"}}}

    table, _ = catalog._dataset("src", "ds", contract, [], {}, set(), {"xy": "Nine digits."})

    assert table["columns"][0]["description"] == "Identifier `xy` (Nine digits)."
