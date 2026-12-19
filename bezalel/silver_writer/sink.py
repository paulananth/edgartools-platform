"""Where silver rows land: one small interface, so a warehouse sink can follow the
PostgreSQL one (plan decision 36) without the writer changing."""

from __future__ import annotations

from typing import Iterable, Protocol


class Sink(Protocol):
    def spec(self, table: str) -> dict:
        """The registered spec of a table; a table with no registered spec is refused."""

    def write(self, spec: dict, rows: Iterable[dict], within: dict[str, list] | None = None) -> dict:
        """Write one delivery of rows (the spec's columns) as the spec's load mode says, all or nothing, and count
        what changed, and the change id it recorded for the builds that read the table (`change`, None when none
        does). With `within` ({key column: values}), a snapshot replaces only those partitions' rows."""


# Compatibility import for existing callers. All selected destinations use the
# same implementation.
from .relational import DatabaseSink
PostgresSink = DatabaseSink
