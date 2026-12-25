"""The AutoOntology reader reads every relation of the stores its source names, writes none and reads no other store; invented data only."""
import importlib.util
import time
from pathlib import Path

import psycopg
import pytest

from tests.support import pg16

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-readers.py"
spec = importlib.util.spec_from_file_location("catalog_readers", SCRIPT)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)
spec = importlib.util.spec_from_file_location("catalog_auto_verify", SCRIPT.with_name("catalog-auto-verify.py"))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)
spec = importlib.util.spec_from_file_location("catalog_scope", SCRIPT.with_name("catalog-scope.py"))
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)


def test_the_reader_reads_every_table_and_view_of_its_stores_and_a_table_added_later_after_the_next_provisioning(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            for schema, table in (("silver", "visit_row"), ("silver", "lab_row"), ("mdm", "master_row"), ("other", "private_row")):
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
                cur.execute(f"CREATE TABLE {schema}.{table} (id bigint)")
            cur.execute("CREATE VIEW silver.visit_view AS SELECT id FROM silver.visit_row")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_reader", "stores": ["silver", "mdm"]}
        reader_file = tmp_path / "reader.env"

        _, result = readers.provision(source, {}, reader_file, plain_loopback=True)

        assert result["readable_relations"] == 4  # visit_row, lab_row, visit_view and master_row; other.private_row is unreadable
        assert result["writable_relations"] == 0

        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            cur.execute("CREATE TABLE mdm.added_row (id bigint)")
        _, result = readers.provision(source, {}, reader_file, plain_loopback=True)

        assert result["readable_relations"] == 5  # a saved reader that no longer matches is granted the new table


def test_a_store_the_source_no_longer_names_is_no_longer_readable_after_the_next_provisioning(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            for schema, table in (("silver", "visit_row"), ("rdm", "code_row")):
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
                cur.execute(f"CREATE TABLE {schema}.{table} (id bigint)")
            cur.execute("CREATE SCHEMA reference")
            cur.execute("CREATE VIEW reference.ref_wards AS SELECT id FROM rdm.code_row")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        reader_file = tmp_path / "reader.env"
        readers.provision({"variable": "DATA_DATABASE_URL", "role": "invented_reader", "stores": ["silver", "rdm"]}, {}, reader_file,
                          plain_loopback=True)

        reader, result = readers.provision({"variable": "DATA_DATABASE_URL", "role": "invented_reader", "stores": ["silver", "reference"]},
                                           {}, reader_file, plain_loopback=True)

        assert result["readable_relations"] == 2  # visit_row and ref_wards: rdm.code_row is read only through its view
        with psycopg.connect(reader) as read, read.cursor() as cur:
            cur.execute("SELECT count(*) FROM reference.ref_wards")
            assert cur.fetchone() == (0,)
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                cur.execute("SELECT count(*) FROM rdm.code_row")


def test_every_readable_relation_is_listed_with_its_live_column_count_in_a_store_or_not():
    with pg16.server() as server, psycopg.connect(server.url(driver="postgresql"), autocommit=True) as admin, admin.cursor() as cur:
        cur.execute("CREATE SCHEMA silver")
        cur.execute("CREATE TABLE silver.visit_row (id bigint, ward text, gone text)")
        cur.execute("ALTER TABLE silver.visit_row DROP COLUMN gone")
        cur.execute("CREATE SCHEMA ext")
        cur.execute("CREATE VIEW ext.stats AS SELECT 1 AS calls")
        assert {key: columns for key, columns in readers.readable(cur).items() if key[0] in ("silver", "ext")} == {
            ("silver", "visit_row"): 2, ("ext", "stats"): 1}


def test_a_server_that_asks_for_a_password_without_tls_is_not_one_that_insists_on_tls():
    with pg16.server() as server, psycopg.connect(server.url(driver="postgresql"), autocommit=True) as admin:
        if server.port is None:
            pytest.skip("TLS is a matter of a network port")
        url = server.url(driver="postgresql")
        assert not scope.refuses_plain(url)

        rules = admin.execute("SHOW hba_file").fetchone()[0]
        admin.execute(f"COPY (SELECT 'hostssl all all all scram-sha-256') TO '{rules}'")
        admin.execute("SELECT pg_reload_conf()")
        deadline = time.monotonic() + 10
        while not scope.refuses_plain(url) and time.monotonic() < deadline:
            time.sleep(0.1)
        assert scope.refuses_plain(url)


def test_only_what_a_deleted_table_left_is_counted_and_removed_with_its_search_rows():
    with pg16.server() as server, psycopg.connect(server.url(driver="postgresql"), autocommit=True) as admin, admin.cursor() as cur:
        cur.execute("""CREATE TABLE catalog_table (id text); CREATE TABLE sql_attribute__term (term_id text);
            CREATE TABLE term (id text, name_certified bool DEFAULT false, description_certified bool DEFAULT false, imported_id text); CREATE TABLE table__term (table_id text, term_id text);
            CREATE TABLE column_attribute (id text, table_id text); CREATE SCHEMA vdb; CREATE TABLE vdb.semantic_layer (langchain_metadata json);
            INSERT INTO catalog_table VALUES ('visit'); INSERT INTO term (id) VALUES ('kept'), ('alone'), ('in-sql');
            INSERT INTO term VALUES ('named', true, false, NULL), ('described', false, true, NULL), ('imported', false, false, 'i');
            INSERT INTO sql_attribute__term VALUES ('in-sql'); INSERT INTO table__term VALUES ('visit', 'kept');
            INSERT INTO column_attribute VALUES ('kept-a', 'visit'), ('alone-a', 'gone'), ('no-table', '');
            INSERT INTO vdb.semantic_layer SELECT json_build_object('id', id) FROM (SELECT id FROM term UNION ALL SELECT id FROM column_attribute) x""")

        assert verify.left_over(cur) == 2
        assert verify.left_over(cur, remove=True) == 2
        assert verify.left_over(cur) == 0

        cur.execute("SELECT langchain_metadata->>'id' FROM vdb.semantic_layer ORDER BY 1")
        assert {row[0] for row in cur.fetchall()} == {"kept", "in-sql", "named", "described", "imported", "kept-a", "no-table"}


def test_a_compilation_that_starts_during_the_removal_waits_and_one_that_runs_stops_it():
    with pg16.server() as server:
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin:
            admin.execute("""CREATE TABLE catalog_table (id text); CREATE TABLE sql_attribute__term (term_id text);
                CREATE TABLE term (id text, name_certified bool DEFAULT false, description_certified bool DEFAULT false, imported_id text);
                CREATE TABLE table__term (table_id text, term_id text); CREATE TABLE column_attribute (id text, table_id text);
                CREATE SCHEMA vdb; CREATE TABLE vdb.semantic_layer (langchain_metadata json); INSERT INTO term (id) VALUES ('alone')""")

            def compilation_starts():
                with psycopg.connect(url, options="-c lock_timeout=200") as compiler, pytest.raises(psycopg.errors.LockNotAvailable):
                    compiler.execute("INSERT INTO term (id) VALUES ('being-made')")
                return False

            with psycopg.connect(url) as removal, removal.cursor() as cur, pytest.raises(ValueError):
                verify.remove_left_over(cur, lambda: True)
            assert admin.execute("SELECT id FROM term").fetchall() == [("alone",)]

            with psycopg.connect(url) as writer:
                writer.execute("INSERT INTO term (id) VALUES ('not-yet-saved')")
                with psycopg.connect(url, options="-c statement_timeout=15000") as removal, removal.cursor() as cur:
                    with pytest.raises(psycopg.errors.LockNotAvailable):  # it gives up, so no other write queues behind it for long
                        verify.remove_left_over(cur, lambda: False)
                    removal.rollback()
                writer.rollback()

            with psycopg.connect(url) as removal, removal.cursor() as cur:
                assert verify.remove_left_over(cur, compilation_starts) == 1
            assert admin.execute("SELECT id FROM term").fetchall() == []


def test_a_generated_sql_attribute_that_reads_outside_the_stores_is_left_over_and_its_term_goes_with_it():
    with pg16.server() as server, psycopg.connect(server.url(driver="postgresql"), autocommit=True) as admin, admin.cursor() as cur:
        cur.execute("""CREATE TABLE catalog_table (id text); CREATE TABLE table__term (table_id text, term_id text);
            CREATE TABLE term (id text, name_certified bool DEFAULT false, description_certified bool DEFAULT false, imported_id text);
            CREATE TABLE column_attribute (id text, table_id text); CREATE SCHEMA vdb; CREATE TABLE vdb.semantic_layer (langchain_metadata json);
            CREATE TABLE sql_attribute (id text, expression text, source text, certified bool DEFAULT false);
            CREATE TABLE sql_attribute__term (attribute_id text, term_id text);
            INSERT INTO term (id) VALUES ('ward-codes'), ('beds');
            INSERT INTO sql_attribute VALUES ('outside', 'SELECT * FROM silver.visit v JOIN codes.ward w ON w.code = v.ward', 'sql', false),
                ('comma', 'SELECT * FROM silver.visit v, "Codes".ward w', 'sql', false),
                ('inside', 'SELECT EXTRACT(YEAR FROM v.day), v.a IS DISTINCT FROM v.b FROM Silver.visit v JOIN reference.ref_wards w ON w.code = v.ward', 'sql', false),
                ('alias', 'SELECT codes_seen.ward FROM silver.visit codes_seen', 'sql', false),
                ('by-hand', 'SELECT * FROM codes.ward', 'manual', false), ('certified', 'SELECT * FROM codes.ward', 'sql', true);
            INSERT INTO sql_attribute__term VALUES ('outside', 'ward-codes'), ('comma', 'ward-codes'), ('inside', 'beds'), ('alias', 'beds'), ('by-hand', 'beds'), ('certified', 'beds');
            INSERT INTO vdb.semantic_layer SELECT json_build_object('id', id) FROM (SELECT id FROM term UNION ALL SELECT id FROM sql_attribute) x""")

        outside = {"codes", "Codes", "vdb"}  # the database's schemas that are not stores
        assert verify.left_over(cur, outside) == 2
        assert verify.left_over(cur, outside, remove=True) == 3  # the two attributes, then the term only they used
        assert verify.left_over(cur, outside) == 0

        cur.execute("SELECT id FROM sql_attribute ORDER BY 1")
        assert [row[0] for row in cur.fetchall()] == ["alias", "by-hand", "certified", "inside"]
        cur.execute("SELECT langchain_metadata->>'id' FROM vdb.semantic_layer ORDER BY 1")
        assert [row[0] for row in cur.fetchall()] == ["alias", "beds", "by-hand", "certified", "inside"]


def test_a_source_whose_first_schema_only_holds_a_stores_views_connects_to_that_stores_database(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            for schema in ("mdm", "master"):
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            cur.execute("CREATE TABLE mdm.master_row (id bigint)")
            cur.execute("CREATE VIEW master.ward AS SELECT id FROM mdm.master_row")
        # the owner login's file names the data database alone, as a real one does
        owner = {"DATA_URL": server.url(driver="postgresql+psycopg2")}
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_view_reader", "stores": ["master"]}

        _, result = readers.provision(source, owner, tmp_path / "reader.env", plain_loopback=True)

        assert result["readable_relations"] == 1  # the view; the table it reads stays unreadable


def test_a_withheld_column_is_read_through_neither_the_table_nor_its_view_even_after_an_earlier_grant(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            cur.execute("CREATE SCHEMA silver")
            cur.execute("CREATE TABLE silver.visit_row (id bigint, ward text, badge text)")
            cur.execute("INSERT INTO silver.visit_row VALUES (1, 'north', 'invented-badge')")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        reader_file = tmp_path / "reader.env"
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_shown_reader", "stores": ["silver", "silver_shown"]}
        readers.provision({**source, "stores": ["silver"]}, {}, reader_file, plain_loopback=True)  # reads every column

        withheld = {"silver.visit_row": ["badge"]}
        reader, result = readers.provision({**source, "withheld": withheld}, {}, reader_file, plain_loopback=True)

        assert result["readable_relations"] == 1  # silver_shown.visit_row alone
        with psycopg.connect(reader, autocommit=True) as read, read.cursor() as cur:
            cur.execute("SELECT * FROM silver_shown.visit_row")
            assert cur.fetchall() == [(1, "north")]
            for refused in ("SELECT badge FROM silver.visit_row", "SELECT ward FROM silver.visit_row"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    cur.execute(refused)

        reader, _ = readers.provision({**source, "withheld": {"silver.visit_row": ["badge", "ward"]}}, {}, reader_file,
                                      plain_loopback=True)  # one more column withheld later

        with psycopg.connect(reader, autocommit=True) as read, read.cursor() as cur:
            cur.execute("SELECT * FROM silver_shown.visit_row")
            assert cur.fetchall() == [(1,)]


def test_the_latest_view_holds_one_row_per_key_from_the_latest_filing(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            cur.execute("CREATE SCHEMA silver")
            cur.execute("CREATE TABLE silver.visit (slip text, ward text, outcome text, is_new text)")
            cur.execute("CREATE TABLE silver.slip (slip text, patient text, filed date, patient_note text)")
            cur.execute("INSERT INTO silver.slip VALUES ('a1', 'p1', '2026-01-01', 'x'), ('a2', 'p1', '2026-02-01', 'x'), ('a3', 'p2', '2026-01-01', 'x')")
            # p1 amends the north slip; a ward with no name is a ward of its own
            cur.execute("INSERT INTO silver.visit VALUES ('a1', 'north', 'first', 'Y'), ('a2', 'north', 'amended', 'N'), "
                        "('a1', '', 'unnamed', 'N'), ('a3', 'north', 'other', 'N')")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        latest = {"silver.visit_latest": {"of": "silver.visit", "filed_in": "silver.slip", "on": "slip",
                                          "one_row_per": ["patient", "ward"], "latest_by": ["filed", "slip"],
                                          "any_yes": ["is_new"]}}
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_latest_reader", "stores": ["silver", "silver_shown"],
                  "latest": latest, "withheld": {"silver.slip": ["patient_note"]}}

        reader, _ = readers.provision(source, {}, tmp_path / "reader.env", plain_loopback=True)

        with psycopg.connect(reader, autocommit=True) as read, read.cursor() as cur:
            cur.execute("SELECT patient, ward, outcome, is_new FROM silver_shown.visit_latest ORDER BY patient, ward")
            # an earlier filing's yes stands, though the latest one says no
            assert cur.fetchall() == [("p1", "", "unnamed", "N"), ("p1", "north", "amended", "Y"), ("p2", "north", "other", "N")]
            with pytest.raises(psycopg.errors.UndefinedColumn):  # a withheld column is in no view of the schema
                cur.execute("SELECT patient_note FROM silver_shown.visit_latest")


def test_the_latest_view_orders_filing_numbers_as_numbers_and_names_the_master_by_id(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            cur.execute("CREATE SCHEMA silver")
            cur.execute("CREATE SCHEMA master")
            cur.execute("CREATE TABLE silver.visit (slip text, patient text, outcome text, cleared text)")
            # slip 100 is later than slip 99, though it sorts before it as text
            cur.execute("INSERT INTO silver.visit VALUES ('99', 'p1', 'first', 'Yes'), ('100', 'p1', 'amended', 'No'), "
                        "('5', 'p2', 'two masters', 'Not yet'), ('6', 'p3', 'no master', NULL)")
            cur.execute("CREATE TABLE master.identifier (entity_id text, entity_type text, identifier_type text, value text)")
            cur.execute("INSERT INTO master.identifier VALUES ('m1', 'person', 'badge', 'p1'), ('x', 'company', 'badge', 'p1'), "
                        "('m2', 'person', 'badge', 'p2'), ('m3', 'person', 'badge', 'p2')")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        latest = {"silver.visit_latest": {"of": "silver.visit", "one_row_per": ["patient"], "latest_by": ["slip"], "numbers": ["slip"], "any_yes": ["cleared"],
                                          "masters": {"person_entity_id": {"column": "patient", "identifier_type": "badge",
                                                                           "entity_type": "person"}}}}
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_master_reader", "stores": ["silver", "silver_shown"],
                  "latest": latest}

        reader, _ = readers.provision(source, {}, tmp_path / "reader.env", plain_loopback=True)

        with psycopg.connect(reader, autocommit=True) as read, read.cursor() as cur:
            cur.execute("SELECT patient, outcome, person_entity_id FROM silver_shown.visit_latest ORDER BY patient")
            assert cur.fetchall() == [("p1", "amended", "m1"), ("p2", "two masters", None), ("p3", "no master", None)]
            cur.execute("SELECT patient, cleared FROM silver_shown.visit_latest ORDER BY patient")
            # a yes spelled 'Yes' stands too; with no yes the latest filing's own words stay
            assert cur.fetchall() == [("p1", "Yes"), ("p2", "Not yet"), ("p3", None)]


def test_a_withheld_column_the_table_does_not_have_stops_the_provisioning(tmp_path, monkeypatch):
    """A renamed column must not be shown in silence."""
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            cur.execute("CREATE SCHEMA silver")
            cur.execute("CREATE TABLE silver.visit_row (id bigint, badge_number text)")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_renamed_reader", "stores": ["silver", "silver_shown"],
                  "withheld": {"silver.visit_row": ["badge"]}}

        with pytest.raises(ValueError, match="badge"):
            readers.provision(source, {}, tmp_path / "reader.env", plain_loopback=True)
