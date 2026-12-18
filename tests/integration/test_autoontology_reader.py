"""The AutoOntology reader reads every relation of the stores its source names, writes none and reads no other store; invented data only."""
import importlib.util
from pathlib import Path

import psycopg
import pytest

from tests.support import pg16

SCRIPT = Path(__file__).parents[2] / "skills/auto-ontology/scripts/catalog-readers.py"
spec = importlib.util.spec_from_file_location("catalog_readers", SCRIPT)
readers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readers)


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
