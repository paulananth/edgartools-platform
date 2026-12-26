"""The completeness of a silver table: how many of its rows fill each column. Invented."""
from sqlalchemy import text

from bezalel.silver_writer import database


def test_each_column_is_counted_and_a_name_that_is_no_silver_table_is_left_out(database_factory):
    with database_factory() as (engine, _, _):
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS silver"))
            conn.execute(text("CREATE TABLE silver.invented (a BIGINT, b VARCHAR)"))
            conn.execute(text("INSERT INTO silver.invented VALUES (1,'x'),(2,NULL),(NULL,NULL)"))
        assert database.filled(engine, ["invented", "some.source.v1"]) == {"invented": (3, {"a": 2, "b": 1})}
