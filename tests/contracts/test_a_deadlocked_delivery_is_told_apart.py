"""A delivery the database ended for another is told apart from any other refusal, by its SQLSTATE."""
import pytest

from bezalel.silver_writer.relational import Contended, delivery_refusal


class DriverError(Exception):
    """A driver's error as SQLAlchemy carries it: `orig`, with a SQLSTATE."""

    def __init__(self, *args, **stated):
        super().__init__(*args)
        self.__dict__.update(stated)


@pytest.mark.parametrize("driver_error, again", [
    (DriverError("deadlock detected", pgcode="40P01"), True),
    (DriverError("could not serialize access", pgcode="40001"), True),
    (DriverError("duplicate key", pgcode="23505"), False),
])
def test_only_a_delivery_ended_for_another_is_sent_again(driver_error, again):
    refused = DriverError("refused", orig=driver_error)
    assert isinstance(delivery_refusal("visit", refused), Contended) is again
