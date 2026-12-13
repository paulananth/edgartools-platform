"""A merged batch is recorded in the Change Journal at the run's time in UTC, whatever offset the run was given."""

from bezalel.workers.mastering_merge import _record


class _Journal:
    def __init__(self):
        self.appended = []

    def append(self, value):
        self.appended.append(value)


def test_a_batch_of_a_run_dated_in_another_offset_is_recorded_at_that_instant_in_utc():
    journal = _Journal()
    _record(journal, {"claim": {"run_id": "00000000-0000-4000-8000-000000000001"}},
            {"as_of": "2026-12-13T12:00:00-05:00"},
            {"source_code": "fixture.rows", "path": "batch-1.json", "sha256": "a" * 64}, "key-1",
            [{"file": "f1", "records": 2}])
    assert journal.appended[0]["occurred_at"] == "2026-12-13T17:00:00+00:00"
