"""A relationship type is a value of the silver relationship table: the catalog gives it a term, not a table."""
from bezalel.rules import catalog, files


def test_each_pinned_type_is_a_glossary_term_and_none_is_a_table():
    plan = catalog.plan(files.INSTALL / "rules")

    assert not [t for t in plan["tables"] if t["databaseSchema"].endswith(".mdm.relationships")]
    assert not [s for s in plan["schemas"] if s["name"] == "relationships"]
    terms = {t["name"]: t for t in plan["glossary_terms"]}
    assert len(terms["IS_SUBSIDIARY_OF"]["description"].split("Allowed endpoints: from ")) == 2  # the ends are on the term
    assert all(name in terms for name in ("AUDITED_BY", "ISSUED_BY", "SUCCESSOR_ENTITY", "IS_FEEDER_TO"))
    assert not any("table" in term for term in terms.values() if term["name"].isupper())
    assert "relationship" in {t["name"] for t in plan["tables"]}  # the table that holds the types is still there
