"""A Change Journal held in memory, for tests that need no database (ticket 22)."""

from __future__ import annotations


class MemoryJournal:
    def __init__(self):
        self.events: dict[tuple[str, str], dict] = {}

    def append(self, value: dict) -> dict:
        from bezalel.change_journal import JournalConflict

        key = (value["producer"], value["event_key"])
        if self.events.setdefault(key, value) != value:
            raise JournalConflict("Producer event key already names different content")
        return {"event": value}

    def get(self, producer: str, event_key: str) -> dict | None:
        found = self.events.get((producer, event_key))
        return None if found is None else {"event": found}

    def key_prefixes(self, producer: str, source: str, event_type: str, length: int) -> dict[str, str]:
        return {key[:length]: value["run_id"] for (made_by, key), value in self.events.items()
                if made_by == producer and value["source"] == source and value["event_type"] == event_type}

    def found(self, producer: str, event_keys: list[str]) -> set[str]:
        return {key for key in event_keys if (producer, key) in self.events}
