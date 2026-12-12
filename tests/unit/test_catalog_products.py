"""The catalog's data products and display words are configuration (`sources/catalog-products.yaml`): the publisher
names no table and no source."""
from __future__ import annotations

import shutil

import pytest

from edgar_warehouse.rules import catalog, files


@pytest.fixture
def tree(tmp_path):
    shutil.copytree(files.ROOT, tmp_path / "rules")
    shutil.copytree(files.sources_root(), tmp_path / "sources")
    # one products file, the packs' parts folded in, so a test edits all of it in one place
    products = tmp_path / "sources" / catalog.PRODUCTS
    products.write_text(files.dumps(files.combined(products)))
    for part in products.parent.glob(f"{products.stem}.*.yaml"):
        part.unlink()
    return tmp_path


def test_without_the_products_file_the_catalog_has_no_product(tree):
    (tree / "sources" / catalog.PRODUCTS).unlink()
    assert catalog.plan(tree / "rules")["products"] == []


def test_a_product_names_its_tables_and_inputs(tree):
    path = tree / "sources" / catalog.PRODUCTS
    body = files.load(path)
    body["products"] = {"invented_facts": {
        "display_name": "Invented facts", "domain": "company", "type": "DERIVED_DATA",
        "description": "Invented.", "tables": ["company_fact", "company_line_item"], "inputs": ["company_fact"]}}
    path.write_text(files.dumps(body))
    (product,) = catalog.plan(tree / "rules")["products"]
    assert (product["name"], product["displayName"], product["dataProductType"]) == (
        "invented_facts", "Invented facts", "DERIVED_DATA")
    assert [t.rsplit(".", 1)[1] for t in product["tables"]] == ["company_fact", "company_line_item"]
    assert [t.rsplit(".", 1)[1] for t in product["inputs"]] == ["company_fact"]


def test_a_product_with_an_unknown_key_is_refused(tree):
    path = tree / "sources" / catalog.PRODUCTS
    body = files.load(path)
    body["products"]["company_master"]["owner"] = "invented"
    path.write_text(files.dumps(body))
    with pytest.raises(catalog.CatalogError, match="company_master"):
        catalog.plan(tree / "rules")


def test_a_display_word_comes_from_the_file(tree):
    path = tree / "sources" / catalog.PRODUCTS
    body = files.load(path)
    body["words"] = {}
    path.write_text(files.dumps(body))
    names = {s["name"]: s["displayName"] for s in catalog.plan(tree / "rules")["pipeline_services"]}
    assert any(name.endswith("-source-gleif") and shown == "Gleif" for name, shown in names.items())


@pytest.mark.parametrize("change, why", [
    (lambda body: ["not", "a", "mapping"], "holds `words` and `products`"),
    (lambda body: {**body, "products": {"company_master": {**body["products"]["company_master"], "domain": "invented"}}},
     "not a published domain")])
def test_a_products_file_that_is_not_a_mapping_or_names_an_unknown_domain_is_refused(tree, change, why):
    path = tree / "sources" / catalog.PRODUCTS
    path.write_text(files.dumps(change(files.load(path))))
    with pytest.raises(catalog.CatalogError, match=why):
        catalog.plan(tree / "rules")
