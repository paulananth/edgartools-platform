"""The store's reference views, on each engine: one per published code set, over that code set's one published version."""

import pytest
import sqlalchemy as sa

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
                                 "('iso-4217-currencies', '0', 'DEM', 'Mark', 'x'), ('iso-3166-countries', '1', 'FR', 'France', 'x')")
        yield engine, runtime, role


@pytest.fixture
def owner(stores):
    return stores[0]


def test_each_published_code_set_reads_as_its_own_view_of_its_one_version_and_nothing_else(owner, tmp_path):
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


def test_a_reader_granted_a_view_still_reads_it_after_the_next_run_moves_it_to_another_version(stores, tmp_path):
    owner, runtime, role = stores
    reference.reference_views(owner, published(tmp_path / "before", ("iso-4217-currencies", "0")))
    mysql = owner.dialect.name == "mysql"
    reader = f"'{role}'@'%'" if mysql else owner.dialect.identifier_preparer.quote(role)
    with owner.begin() as grant:
        if not mysql:
            grant.exec_driver_sql(f"GRANT USAGE ON SCHEMA reference TO {reader}")
        grant.execute(sa.text(f"GRANT SELECT ON reference.ref_iso_4217_currencies TO {reader}"))
    reference.reference_views(owner, published(tmp_path / "after", ("iso-4217-currencies", "1")))
    if mysql:  # a MySQL schema is a database: the reader connects to the one it was granted
        runtime = sa.create_engine(runtime.url.set(database=reference.SCHEMA))
    with runtime.connect() as read:
        assert read.exec_driver_sql("SELECT * FROM reference.ref_iso_4217_currencies").fetchall() == [("EUR", "Euro")]
