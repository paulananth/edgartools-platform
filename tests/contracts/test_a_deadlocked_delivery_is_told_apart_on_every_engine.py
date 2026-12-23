"""A delivery the database ended for another is told apart from any other refusal, however the engine's driver says it."""
import pytest

from bezalel.silver_writer.relational import Contended, delivery_refusal


class DriverError(Exception):
    """A driver's error as SQLAlchemy carries it: `orig`, with a SQLSTATE (psycopg) or an error number (PyMySQL)."""

    def __init__(self, *args, **stated):
        super().__init__(*args)
        self.__dict__.update(stated)


@pytest.mark.parametrize("driver_error, again", [
    (DriverError("deadlock detected", pgcode="40P01"), True),
    (DriverError("could not serialize access", pgcode="40001"), True),
    (DriverError(1213, "Deadlock found when trying to get lock"), True),
    (DriverError("duplicate key", pgcode="23505"), False),
    (DriverError(1062, "Duplicate entry"), False),
])
def test_only_a_delivery_ended_for_another_is_sent_again(driver_error, again):
    refused = DriverError("refused", orig=driver_error)
    assert isinstance(delivery_refusal("visit", refused), Contended) is again
