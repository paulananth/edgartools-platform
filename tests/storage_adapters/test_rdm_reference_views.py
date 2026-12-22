"""The store's reference views, on each engine: one per published code set, over that code set's one published version."""

import pytest
import sqlalchemy as sa

from bezalel.control_contract import Blocked
from bezalel.database_connections import connect
from bezalel.gold import views
from bezalel.rdm import reference

RULE = {"source": "rdm.published_code", "published": "reference/published", "name": "ref_{code_set}",
        "columns": ["code", "label"], "requirement": "rdm_code_set"}


def published(root, *code_sets):
    for code_set, version in code_sets:
        (root / "reference" / "published" / code_set / version).mkdir(parents=True)
    return views.code_set_views({"code_sets": RULE}, root)


@pytest.fixture
def stores(database_factory):
    with database_factory() as (engine, runtime, role):
        if engine.dialect.name == "mssql":
            pytest.skip("RDM runs on PostgreSQL and MySQL")
        with engine.begin() as made:
            for schema in ("rdm", reference.SCHEMA):
                made.exec_driver_sql(f"DROP SCHEMA IF EXISTS {schema}{' CASCADE' if engine.dialect.name == 'postgresql' else ''}")
            made.execute(sa.schema.CreateSchema("rdm"))
            made.exec_driver_sql("CREATE TABLE rdm.published_code (code_set VARCHAR(64), version VARCHAR(16), code VARCHAR(16), "
                                 "label VARCHAR(64), sha256 VARCHAR(64))")
            made.exec_driver_sql("INSERT INTO rdm.published_code VALUES ('iso-4217-currencies', '1', 'EUR', 'Euro', 'x'), "
                                 "('iso-3166-countries', '1', 'FR', 'France', 'x')")
        yield engine, runtime, role


@pytest.fixture
def owner(stores):
    return stores[0]


def test_each_published_code_set_reads_as_its_own_view_of_its_published_codes_and_nothing_else(owner, tmp_path):
    made = reference.reference_views(owner, published(tmp_path, ("iso-4217-currencies", "1"), ("iso-3166-countries", "1")))
    assert made == ["ref_iso_3166_countries", "ref_iso_4217_currencies"]
    with owner.connect() as read:
        assert read.exec_driver_sql("SELECT * FROM reference.ref_iso_4217_currencies").fetchall() == [("EUR", "Euro")]
        assert read.exec_driver_sql("SELECT * FROM reference.ref_iso_3166_countries").fetchall() == [("FR", "France")]


def test_a_code_set_no_longer_published_loses_its_view_and_a_second_run_changes_nothing(owner, tmp_path):
    reference.reference_views(owner, published(tmp_path / "before", ("iso-4217-currencies", "1"), ("iso-3166-countries", "1")))
    now = published(tmp_path / "after", ("iso-4217-currencies", "1"))
    assert reference.reference_views(owner, now) == ["ref_iso_4217_currencies"]
    assert reference.reference_views(owner, now) == ["ref_iso_4217_currencies"]
    assert sa.inspect(owner).get_view_names(schema=reference.SCHEMA) == ["ref_iso_4217_currencies"]


def test_no_published_folder_is_refused_and_leaves_the_views_as_they_were(owner, tmp_path):
    reference.reference_views(owner, published(tmp_path, ("iso-4217-currencies", "1")))
    with pytest.raises(ValueError, match="no published code set"):
        reference.reference_views(owner, [])
    assert sa.inspect(owner).get_view_names(schema=reference.SCHEMA) == ["ref_iso_4217_currencies"]


def publish(owner, code_set, version, *rows):
    """What a publish leaves: the code set's one published version, the one it replaces deleted in the same transaction."""
    with owner.begin() as made:
        made.execute(sa.text("DELETE FROM rdm.published_code WHERE code_set = :s"), {"s": code_set})
        for code, label in rows:
            made.execute(sa.text("INSERT INTO rdm.published_code VALUES (:s, :v, :c, :l, 'x')"),
                         {"s": code_set, "v": version, "c": code, "l": label})


def reader_of(stores):
    owner, runtime, role = stores
    mysql = owner.dialect.name == "mysql"
    reader = f"'{role}'@'%'" if mysql else owner.dialect.identifier_preparer.quote(role)
    with owner.begin() as grant:
        if not mysql:
            grant.exec_driver_sql(f"GRANT USAGE ON SCHEMA reference TO {reader}")
        grant.execute(sa.text(f"GRANT SELECT ON reference.ref_iso_4217_currencies TO {reader}"))
    # a MySQL schema is a database: the reader connects to the one it was granted
    return sa.create_engine(runtime.url.set(database=reference.SCHEMA)) if mysql else runtime


def test_a_view_follows_each_publish_of_its_code_set_with_no_rerun(stores, tmp_path):
    owner = stores[0]
    reference.reference_views(owner, published(tmp_path, ("iso-4217-currencies", "1")))
    publish(owner, "iso-4217-currencies", "2", ("EUR", "Euro"), ("GBP", "Pound sterling"))
    with owner.connect() as read:
        assert sorted(read.exec_driver_sql("SELECT * FROM reference.ref_iso_4217_currencies").fetchall()) == [
            ("EUR", "Euro"), ("GBP", "Pound sterling")]


def test_a_reader_granted_a_view_still_reads_it_after_the_next_run(stores, tmp_path):
    reference.reference_views(stores[0], published(tmp_path / "before", ("iso-4217-currencies", "1")))
    reader = reader_of(stores)
    reference.reference_views(stores[0], published(tmp_path / "after", ("iso-4217-currencies", "2")))
    with reader.connect() as read:
        assert read.exec_driver_sql("SELECT * FROM reference.ref_iso_4217_currencies").fetchall() == [("EUR", "Euro")]


def test_a_member_of_the_group_that_owns_the_schemas_refreshes_the_views_without_the_right_to_make_a_schema(stores, tmp_path):
    owner, runtime, role = stores
    if owner.dialect.name != "postgresql":
        pytest.skip("a group that owns a schema, and a login acting as it, are PostgreSQL's")
    reference.reference_views(owner, published(tmp_path / "before", ("iso-4217-currencies", "1")))
    group = f"{role}_owners"
    quote = owner.dialect.identifier_preparer.quote
    with owner.begin() as made:
        made.exec_driver_sql(f"CREATE ROLE {quote(group)} NOLOGIN")
        made.exec_driver_sql(f"GRANT {quote(group)} TO {quote(role)}")
        for schema in ("rdm", reference.SCHEMA):
            made.exec_driver_sql(f"ALTER SCHEMA {schema} OWNER TO {quote(group)}")
        made.exec_driver_sql(f"ALTER TABLE rdm.published_code OWNER TO {quote(group)}")
        made.exec_driver_sql(f"ALTER VIEW reference.ref_iso_4217_currencies OWNER TO {quote(group)}")
    deployer = connect(runtime.url, "postgresql", runtime_role=group)
    try:
        made = reference.reference_views(deployer, published(tmp_path / "after", ("iso-4217-currencies", "1"),
                                                             ("iso-3166-countries", "1")))
        assert made == ["ref_iso_3166_countries", "ref_iso_4217_currencies"]
    finally:
        deployer.dispose()
        with owner.begin() as undone:
            for schema in ("rdm", reference.SCHEMA):
                undone.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
            undone.exec_driver_sql(f"DROP ROLE {quote(group)}")


def test_a_login_that_makes_roles_is_refused_on_a_reference_schema_a_group_owns(stores, tmp_path):
    owner, _runtime, role = stores
    if owner.dialect.name != "postgresql":
        pytest.skip("a group that owns a schema is PostgreSQL's")
    reference.reference_views(owner, published(tmp_path, ("iso-4217-currencies", "1")))
    group = f"{role}_owners"
    quote = owner.dialect.identifier_preparer.quote
    with owner.begin() as made:
        made.exec_driver_sql(f"CREATE ROLE {quote(group)} NOLOGIN")
        made.exec_driver_sql(f"GRANT {quote(group)} TO {quote(role)}")
        made.exec_driver_sql(f"ALTER SCHEMA {reference.SCHEMA} OWNER TO {quote(group)}")
    try:
        with pytest.raises(Blocked, match="a group's to change"):
            reference.reference_views(owner, published(tmp_path / "again", ("iso-4217-currencies", "1")))
    finally:
        with owner.begin() as undone:
            undone.exec_driver_sql(f"DROP SCHEMA {reference.SCHEMA} CASCADE")
            undone.exec_driver_sql(f"DROP ROLE {quote(group)}")
