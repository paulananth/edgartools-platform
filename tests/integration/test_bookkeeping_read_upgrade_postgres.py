"""`bookkeeping migrate` on a store that holds runs: the current schema stays as it is, an earlier one is refused."""
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from bezalel.bookkeeping.clean.database import migrate
from bezalel.bookkeeping.clean.engine import Bookkeeping
from bezalel.control_contract import Blocked, canonical
from tests.support import pg16


def test_migrate_keeps_a_populated_current_store_and_refuses_an_earlier_schema():
    with pg16.server() as server:
        admin = create_engine(server.url("postgres", driver="postgresql"))
        owner = runtime = None
        try:
            with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                conn.exec_driver_sql("CREATE DATABASE bookkeeping")
                conn.exec_driver_sql("CREATE ROLE read_proof_runtime LOGIN PASSWORD 'test' NOSUPERUSER NOCREATEDB NOCREATEROLE")
            owner = create_engine(server.url("bookkeeping", driver="postgresql"))
            runtime = create_engine(server.url("bookkeeping", "read_proof_runtime", driver="postgresql"))
            saved = migrate(owner, runtime_role="read_proof_runtime")
            assert list(saved) == ["schema.sql", "01-abandoned-run.sql"]
            rid = str(uuid4())
            frozen = {"kind": "source", "name": "invented.source", "target": "reading",
                      "capture": "invented-capture", "integer": 10**50}
            with owner.begin() as conn:
                conn.execute(text("INSERT INTO bookkeeping.pipeline_run(run_id,submission,submission_hash,expected_count) "
                                  "VALUES(CAST(:r AS uuid),CAST(:s AS jsonb),:h,0)"),
                             {"r": rid, "s": canonical(frozen), "h": "a" * 64})
            before = Bookkeeping(owner)._run(rid)
            assert migrate(owner, runtime_role="read_proof_runtime", existing_only=True) == saved
            assert Bookkeeping(runtime)._run(rid) == before
            with owner.begin() as conn:
                conn.exec_driver_sql("COMMENT ON SCHEMA bookkeeping IS '{\"001_control.sql\":\"" + "0" * 64 + "\"}'")
            with pytest.raises(Blocked, match="does not hold this build's schema; rebuild the store"):
                migrate(owner, runtime_role="read_proof_runtime", existing_only=True)
        finally:
            for engine in (runtime, owner, admin):
                if engine is not None:
                    engine.dispose()


def test_init_adds_the_abandoned_state_to_a_populated_store_that_holds_the_schema_alone():
    """A live store installed before the abandoned state: init applies the numbered file, its runs stay, and a run can
    then be abandoned (no other step, no store rebuilt)."""
    from pathlib import Path

    import hashlib
    from bezalel.bookkeeping.clean import database
    from bezalel.bookkeeping.clean.run_storage import execute_ddl

    with pg16.server() as server:
        admin = create_engine(server.url("postgres", driver="postgresql"))
        owner = runtime = None
        try:
            with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                conn.exec_driver_sql("CREATE DATABASE bookkeeping")
                conn.exec_driver_sql("CREATE ROLE abandon_runtime LOGIN PASSWORD 'test' NOSUPERUSER NOCREATEDB NOCREATEROLE")
            owner = create_engine(server.url("bookkeeping", driver="postgresql"))
            runtime = create_engine(server.url("bookkeeping", "abandon_runtime", driver="postgresql"))
            schema = (Path(database.__file__).parent / "migrations" / "schema.sql").read_text()
            with owner.begin() as conn:
                execute_ddl(conn, schema)
                sha = hashlib.sha256(schema.encode()).hexdigest()
                conn.exec_driver_sql("COMMENT ON SCHEMA bookkeeping IS '{\"schema.sql\":\"" + sha + "\"}'")
                rid = str(uuid4())
                conn.execute(text("INSERT INTO bookkeeping.pipeline_run(run_id,submission,submission_hash,expected_count) "
                                  "VALUES(CAST(:r AS uuid),CAST(:s AS jsonb),:h,0)"),
                             {"r": rid, "s": canonical({"kind": "source", "name": "invented.source", "target": "t"}),
                              "h": "a" * 64})
            before = Bookkeeping(owner)._run(rid)
            assert list(migrate(owner, runtime_role="abandon_runtime")) == ["schema.sql", "01-abandoned-run.sql"]
            assert Bookkeeping(runtime)._run(rid) == before
            from argparse import Namespace
            from bezalel.bookkeeping.clean.cli import run_command
            closed = run_command(Bookkeeping(runtime), "abandon", Namespace(run_id=rid, message="invented refusal"))
            assert closed == {"run_id": rid, "state": "abandoned", "checks": {"abandoned": "invented refusal"}}
            assert Bookkeeping(runtime)._run(rid)["state"] == "abandoned"
        finally:
            for engine in (runtime, owner, admin):
                if engine is not None:
                    engine.dispose()
