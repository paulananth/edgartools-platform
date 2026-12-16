"""A master field's definition comes from `sources/catalog-fields.yaml`; invented rules."""
import pytest

from bezalel.rules import catalog


def folder(tmp_path, text):
    (tmp_path / "rules").mkdir()
    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "catalog-fields.yaml").write_text(text)
    return tmp_path / "rules"


def test_each_kinds_fields_are_read_with_their_words(tmp_path):
    root = folder(tmp_path, "kinds:\n  thing:\n    size: How big the thing is,\n      in metres.\n")

    assert catalog._field_words(root) == {"thing": {"size": "How big the thing is, in metres."}}


def test_no_file_gives_no_words(tmp_path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "sources").mkdir()

    assert catalog._field_words(tmp_path / "rules") == {}


@pytest.mark.parametrize("text", ["words: {}\n", "kinds:\n  thing: [size]\n", "kinds:\n  thing:\n    size: ''\n"])
def test_a_file_that_is_not_kinds_of_fields_with_words_is_refused(tmp_path, text):
    with pytest.raises(catalog.CatalogError, match="holds `kinds`"):
        catalog._field_words(folder(tmp_path, text))


def test_a_dataset_column_for_a_master_field_carries_the_fields_words():
    mapped = {"columns": {"fields": {"object": {"fields": {"size": {"value": {"path": "record.size"}}}}}}}
    contract = {"adapter": {"reading": {"read": {"tables": {"mapped": mapped}}}}}

    table, _ = catalog._dataset("src", "ds", contract, ["thing"], {}, set(), {}, {"thing": {"size": "How big it is."}})

    assert table["columns"][0]["description"] == "MDM field `size`: How big it is."
