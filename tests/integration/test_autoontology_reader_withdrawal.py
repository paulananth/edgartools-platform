"""A table whose certification is withdrawn is revoked from the reader at once; invented tables only."""
import importlib.util
from pathlib import Path

import psycopg
import pytest

from tests.support import pg16

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-readers.py"
spec = importlib.util.spec_from_file_location("catalog_readers", SCRIPT)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)


@pytest.fixture(scope="module")
def admin():
    with pg16.server() as server:
        connection = psycopg.connect(server.url(driver="postgresql"), autocommit=True)
        yield connection
        connection.close()


def readable(admin, role):
    with admin.cursor() as cur:
        cur.execute("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='silver' AND c.relkind='r' AND has_table_privilege(%s, c.oid, 'SELECT')""", (role,))
        return sorted(name for (name,) in cur.fetchall())


def test_withdrawing_a_certification_revokes_that_table_and_keeps_the_rest(admin):
    with admin.cursor() as cur:
        cur.execute("CREATE SCHEMA silver")
        for table in ("visit_row", "lab_row", "scan_row"):
            cur.execute(f"CREATE TABLE silver.{table} (id bigint)")
        cur.execute("CREATE ROLE invented_reader LOGIN NOSUPERUSER")

        assert readers.grant_tables(cur, "silver", "invented_reader", ["lab_row", "visit_row"]) == []
        assert readable(admin, "invented_reader") == ["lab_row", "visit_row"]

        assert readers.grant_tables(cur, "silver", "invented_reader", ["visit_row"]) == ["lab_row"]
        assert readable(admin, "invented_reader") == ["visit_row"]

        assert readers.grant_tables(cur, "silver", "invented_reader", []) == ["visit_row"]
        assert readable(admin, "invented_reader") == []


def exposure(tmp_path, tables):
    """An exposure list of invented silver tables, each stating one DQ Check."""
    import yaml

    (tmp_path / "sources").mkdir(exist_ok=True)
    (tmp_path / "destination").mkdir(exist_ok=True)
    for name in tables:
        (tmp_path / "sources" / f"silver-{name}.yaml").write_text(
            yaml.safe_dump({"table": name, "dq_checks": [{"id": "id_filled", "check": "identifier"}]}))
    path = tmp_path / "destination" / "authorised_data_sharing.yaml"
    path.write_text(yaml.safe_dump({
        "layers": {"silver": {"connection": "SILVER_DATABASE_URL", "source_schema": "silver"}},
        "tables": [{"layer": "silver", "table": t, "requirement": f"sources/silver-{t}.yaml", "scope": "history", "grain": "one row"}
                   for t in tables]}))
    return path


def test_provisioning_revokes_a_withdrawn_table_with_a_saved_reader_and_without_one(tmp_path, monkeypatch):
    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin:
            with admin.cursor() as cur:
                cur.execute("CREATE SCHEMA silver")
                for table in ("visit_row", "lab_row"):
                    cur.execute(f"CREATE TABLE silver.{table} (id bigint)")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        # The reader's login is the loopback address of the test server, whatever the owner file's URL names.
        monkeypatch.setattr(readers, "secrets", type("S", (), {"token_urlsafe": staticmethod(lambda n: "test")}))
        path = exposure(tmp_path, ["visit_row", "lab_row"])
        source = {"variable": "SILVER_DATABASE_URL", "role": "invented_reader", "store": "silver"}
        reader_file = tmp_path / "reader.env"

        def provision(certified):
            return readers.provision(source, {}, reader_file, path, plain_loopback=True, certified=certified)[1]

        assert provision({"visit_row", "lab_row"})["revoked"] == []  # a reader is made with both tables
        assert provision({"visit_row", "lab_row"})["revoked"] == []  # a saved reader that still matches reports the same shape
        assert provision({"visit_row"})["revoked"] == ["lab_row"]  # a saved reader loses the withdrawn table
        reader_file.unlink()  # the saved file is lost, the role still reads visit_row
        assert readers.provision(source, {}, reader_file, path, certified=set())[1]["revoked"] == ["visit_row"]


def test_one_source_reads_the_listed_tables_of_every_store_it_names(tmp_path, monkeypatch):
    import yaml

    with pg16.server() as server:
        if server.port is None:
            pytest.skip("the reader's own login is verified over a loopback port")
        url = server.url(driver="postgresql")
        with psycopg.connect(url, autocommit=True) as admin, admin.cursor() as cur:
            for schema, table in (("silver", "visit_row"), ("mdm", "master_row"), ("mdm", "working_row")):
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
                cur.execute(f"CREATE TABLE {schema}.{table} (id bigint)")
        monkeypatch.setattr(readers, "owner_url", lambda owner, store: url)
        (tmp_path / "sources").mkdir()
        (tmp_path / "destination").mkdir()
        for name in ("visit_row", "master_row"):
            (tmp_path / "sources" / f"{name}.yaml").write_text(
                yaml.safe_dump({"table": name, "dq_checks": [{"id": "id_filled", "check": "identifier"}]}))
        path = tmp_path / "destination" / "authorised_data_sharing.yaml"
        path.write_text(yaml.safe_dump({
            "layers": {"silver": {"connection": "DATA_URL", "source_schema": "silver"},
                       "mdm": {"connection": "DATA_URL", "source_schema": "mdm"}},
            "tables": [{"layer": layer, "table": table, "requirement": f"sources/{table}.yaml", "scope": "current", "grain": "one row"}
                       for layer, table in (("silver", "visit_row"), ("mdm", "master_row"))]}))
        source = {"variable": "DATA_DATABASE_URL", "role": "invented_reader", "stores": ["silver", "mdm"]}

        _, result = readers.provision(source, {}, tmp_path / "reader.env", path, plain_loopback=True)

        assert result["readable_relations"] == 2  # visit_row and master_row; working_row is unreadable
        assert result["writable_relations"] == 0
