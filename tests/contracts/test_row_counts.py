"""`row_counts.py` counts what a store holds, whichever engine serves it, and names a table it cannot read by its error
class only."""
import row_counts
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import ProgrammingError


def test_a_store_reports_each_table_with_its_exact_count_and_the_total():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE company (id BIGINT)"))
        connection.execute(text("CREATE TABLE security (id BIGINT)"))
        connection.execute(text("INSERT INTO company VALUES (1), (2), (3)"))

    assert row_counts.report(engine, "mdm") == ["mdm: 2 tables, 3 rows", "  company: 3", "  security: 0"]


def test_a_table_the_login_cannot_count_prints_its_error_class_never_the_message():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE company (id BIGINT)"))
        connection.execute(text("CREATE TABLE security (id BIGINT)"))
        connection.execute(text("INSERT INTO security VALUES (1)"))

    @event.listens_for(engine, "before_cursor_execute")
    def refuse_company(connection, cursor, statement, parameters, context, executemany):
        if "company" in statement and "count" in statement.lower():
            raise ProgrammingError(statement, parameters, Exception("permission denied at host db.example.invalid"))

    lines = row_counts.report(engine, "mdm")

    assert lines == ["mdm: 2 tables, 1 rows", "  company: not readable (ProgrammingError)", "  security: 1"]
