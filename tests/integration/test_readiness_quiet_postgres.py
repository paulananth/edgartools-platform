"""The QUIET check counts the loader's load sessions, never another read made with the same login."""
import sys
from pathlib import Path

import psycopg2

from tests.support import pg16

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "data-operations" / "scripts"))
import readiness  # noqa: E402


def test_a_status_read_with_the_loader_login_is_not_a_load_session():
    with pg16.server() as server:
        admin = psycopg2.connect(server.url("postgres", driver="postgresql"))
        admin.autocommit = True
        admin.cursor().execute(f"CREATE ROLE {readiness.LOADER} LOGIN PASSWORD 'test'")
        read = psycopg2.connect(server.url("postgres", readiness.LOADER, driver="postgresql"), application_name="status-read")
        try:
            with admin.cursor() as cur:
                assert readiness.loader_sessions(cur) == 0
                load = psycopg2.connect(server.url("postgres", readiness.LOADER, driver="postgresql"),
                                        application_name="chain-company-facts-part-1")
                try:
                    assert readiness.loader_sessions(cur) == 1
                finally:
                    load.close()
        finally:
            read.close()
            admin.close()
