"""The completeness of a silver table: how many of its rows fill each column. Invented."""
from sqlalchemy import text

from bezalel.silver_writer import database


def test_each_column_is_counted_and_a_name_that_is_no_silver_table_is_left_out(database_factory):
    with database_factory() as (engine, _, _):
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS silver"))
            conn.execute(text("CREATE TABLE silver.invented (a BIGINT, b VARCHAR)"))
            conn.execute(text("INSERT INTO silver.invented VALUES (1,'x'),(2,NULL),(NULL,NULL)"))
        assert list(database.filled(engine, ["invented", "some.source.v1"])) == [("invented", (3, {"a": 2, "b": 1}))]


def test_a_table_that_cannot_be_counted_in_time_is_said_and_the_next_is_counted(database_factory):
    with database_factory() as (engine, _, _):
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS silver"))
            for name in ("busy", "quiet"):
                conn.execute(text(f"CREATE TABLE silver.{name} (a BIGINT)"))
        with engine.connect() as holder:
            holder.execute(text("LOCK TABLE silver.busy IN ACCESS EXCLUSIVE MODE"))
            found = list(database.filled(engine, ["busy", "quiet"], seconds=1))
            holder.rollback()
        assert [name for name, _ in found] == ["busy", "quiet"]
        assert isinstance(found[0][1], str) and found[1][1] == (0, {"a": 0})
        assert list(database.filled(engine, ["quiet"], total=-1)) == [("quiet", "time limit")]
