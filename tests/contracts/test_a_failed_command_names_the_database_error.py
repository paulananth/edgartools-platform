"""A failed Bookkeeping command reports the database's own line, never the parameters or the address around it."""
from bezalel.workers.control import _reason

FAILED = """Traceback (most recent call last):
sqlalchemy.exc.IntegrityError: (psycopg2.errors.UniqueViolation) duplicate key value violates a unique constraint
[SQL: INSERT INTO invented VALUES (%(name)s)]
[parameters: {'name': 'Invented Bank (U.S.A) Ltd'}]
(Background on this error at: https://sqlalche.me/e/20/gkpj)"""

UNREACHED = """sqlalchemy.exc.OperationalError: (psycopg2.OperationalError) connection to server at "db.example.invalid" failed
(Background on this error at: https://sqlalche.me/e/20/e3q8)"""


def test_the_database_error_line_is_reported_not_a_parameter_that_holds_brackets():
    assert _reason(FAILED).endswith("duplicate key value violates a unique constraint")


def test_a_connection_failure_does_not_report_the_address():
    assert "db.example.invalid" not in _reason(UNREACHED)
