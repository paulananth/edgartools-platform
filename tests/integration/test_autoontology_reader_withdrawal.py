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
