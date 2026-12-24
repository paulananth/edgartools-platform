"""The master views on PostgreSQL: what a reader that is not Gold reads of MDM. Invented wards, beds and identifiers."""
import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from bezalel.mdm import master_views
from bezalel.mdm.store import migrate

CONFIG = {
    "mask": "*********", "masked_identifiers": ["cusip"], "masked_in_master_views": ["filed_cusip"],
    "masked_in_names": {"kinds": ["security"]}, "masked_source_keys": {"kinds": ["security"]},
    "master": {"name_fields": ["name", "legal_name"], "name_value_path": "fields.{field}.value"},
    "objects": [{"name": "dim_company", "kind": "dimension", "master_kind": "company", "attributes": ["sector"]},
                {"name": "dim_security", "kind": "dimension", "master_kind": "security", "attributes": ["ward_note"]},
                {"name": "fact_ward_holding", "kind": "fact", "source": "silver.ward_holding", "key": ["ward", "line"],
                 "links": [{"column": "cusip", "kinds": ["security"], "source_code": "ward.securities", "role": "held"}]},
                {"name": "fact_ward_position", "kind": "fact", "source": "silver.ward_position", "key": ["ward"],
                 "links": [{"column": "security_key", "kinds": ["security"], "source_code": "ward.securities", "role": "held"}]}],
}
# an invented identifier whose shape holds
HELD = "ZZZ00ZZ05"


@pytest.fixture
def mastered(postgres):
    admin, app = postgres
    migrate(admin, application_role=app.url.username)
    masters = [("c1", "company", "c1", {"legal_name": "North Ward Co", "sector": "inpatient"}),
               ("c2", "company", "c1", {"name": "Old name"}),
               ("s1", "security", "s1", {"name": f"North Ward bond {HELD.lower()} 5%", "ward_note": f"swap for {HELD}"})]
    with admin.begin() as made:
        made.execute(text("CREATE SCHEMA IF NOT EXISTS silver"))
        made.execute(text("CREATE TABLE silver.master_binding (source_code text, source_key text, entity_type text, master_id text)"))
        made.execute(text("CREATE TABLE silver.ward_holding (ward text, line bigint, cusip text)"))
        made.execute(text("CREATE TABLE silver.ward_position (ward text, security_key text)"))
        for entity, kind, canonical, fields in masters:
            body = json.dumps({"fields": {key: {"value": value} for key, value in fields.items()}})
            made.execute(text("INSERT INTO mdm.golden_record (entity_id, entity_type, canonical_id, status, body) "
                              "VALUES (:e, :k, :c, 'active', :b)"), {"e": entity, "k": kind, "c": canonical, "b": body})
        for namespace, value, entity in [("cik", "0001", "c2"), ("cik", "0001", "c1"), ("cik", "0002", "c1"),
                                         ("cusip", HELD, "s1"),
                                         ("isin", "GB0000000001", "s1"), ("filed_cusip", "ZZZ00ZZ0X", "s1")]:
            made.execute(text("INSERT INTO mdm.golden_record_identifier VALUES (:n, :v, :e)"), {"n": namespace, "v": value, "e": entity})
        made.execute(text("INSERT INTO silver.master_binding VALUES ('ward.companies', 'k2', 'company', 'c2'), "
                          "('ward.securities', :held, 'security', 's1')"), {"held": HELD})
        made.execute(text("INSERT INTO silver.ward_holding VALUES ('a', 1, :held), ('a', 2, 'UNKNOWN')"), {"held": HELD})
        made.execute(text("INSERT INTO silver.ward_position VALUES ('b', :held)"), {"held": HELD})
    master_views.master_views(admin, CONFIG)
    try:
        yield admin
    finally:
        with admin.begin() as made:
            made.execute(text("DROP SCHEMA master CASCADE"))
            made.execute(text("DELETE FROM mdm.golden_record_identifier"))
            made.execute(text("DELETE FROM mdm.golden_record"))
            made.execute(text("DROP SCHEMA silver CASCADE"))


def rows(engine, query):
    with engine.connect() as read:
        return sorted(tuple(value.strip() if isinstance(value, str) else value for value in row)
                      for row in read.execute(text(query)))


def test_each_master_is_held_once_under_the_id_that_survives(mastered):
    assert rows(mastered, "SELECT entity_id, name FROM master.company") == [("c1", "North Ward Co")]


def test_a_master_shows_its_declared_attributes_and_no_masked_identifier_in_them(mastered):
    assert rows(mastered, "SELECT entity_id, sector FROM master.company") == [("c1", "inpatient")]
    assert rows(mastered, "SELECT ward_note FROM master.security") == [("swap for *********",)]


def test_every_identifier_of_a_master_is_a_row_under_the_surviving_id(mastered):
    assert rows(mastered, "SELECT entity_id, value FROM master.identifier WHERE identifier_type = 'cik'") == [
        ("c1", "0001"), ("c1", "0002")]


def test_a_masked_identifier_shows_neither_as_a_value_nor_in_a_name(mastered):
    assert rows(mastered, "SELECT identifier_type, value FROM master.identifier WHERE entity_type = 'security'") == [
        ("cusip", "*********"), ("filed_cusip", "*********"), ("isin", "GB0000000001")]
    assert rows(mastered, "SELECT name FROM master.security") == [("North Ward bond ********* 5%",)]
    assert rows(mastered, "SELECT source_code, source_key, entity_id FROM master.cross_reference") == [
        ("ward.companies", "k2", "c1")]


def test_a_row_whose_source_key_a_reader_cannot_use_reaches_its_security_by_its_own_key(mastered):
    assert rows(mastered, "SELECT ward, line, entity_id FROM master.ward_holding_held_security") == [("a", 1, "s1")]
    assert rows(mastered, "SELECT ward, entity_id FROM master.ward_position_held_security") == [("b", "s1")]


def test_a_view_no_longer_listed_is_dropped(mastered):
    without = CONFIG | {"objects": CONFIG["objects"][:2]}
    assert "ward_holding_held_security" not in master_views.master_views(mastered, without)
    with mastered.connect() as read:
        assert read.execute(text("SELECT to_regclass('master.ward_holding_held_security')")).scalar() is None


def test_an_unassembled_rules_folder_drops_nothing(mastered):
    with pytest.raises(ValueError, match="assemble"):
        master_views.master_views(mastered, CONFIG | {"objects": []})
    assert rows(mastered, "SELECT entity_id FROM master.company") == [("c1",)]


@pytest.mark.parametrize("view", ["cross_reference", "ward_holding_held_security"])
def test_a_source_key_reaches_its_master_by_the_masters_own_key(mastered, view):
    """A binding holds its master's id as text; converting the master's key instead would leave its index unusable."""
    with mastered.connect() as read:
        plan = "\n".join(line for line, in read.execute(text(f"EXPLAIN (VERBOSE, COSTS OFF) SELECT * FROM master.{view}")))
    assert "(filed.entity_id)::text" not in plan
