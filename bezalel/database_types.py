"""Lossless SQL value transport shared by storage boundaries."""
import json
from datetime import UTC

from sqlalchemy import Text, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator


class ExactJSON(TypeDecorator):
    """Preserve JSON integers and text; do not coerce through JSON numbers."""

    impl = Text
    cache_ok = True

    def __init__(self, *, none_as_null: bool = False):
        """`none_as_null`: Python None is SQL NULL, not the JSON value null."""
        super().__init__()
        self.none_as_null = none_as_null

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(JSONB(none_as_null=self.none_as_null))

    def process_bind_param(self, value, dialect):
        return value

    def process_result_value(self, value, dialect):
        return json.loads(value) if isinstance(value, str) else value


class UTCDateTime(TypeDecorator):
    """UTC instants, kept with their zone."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(DateTime(timezone=True))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("An instant requires an explicit timezone")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
