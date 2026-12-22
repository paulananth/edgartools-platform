"""A link seen before its fund's profile begins is still a link: the profile is asked of the period the record states."""
from types import SimpleNamespace

from bezalel.mdm import relationships

TYPES = {"IS_SUBFUND_OF": {"from": ["company"], "to": ["company"], "to_profile": "fund"}}


def test_an_earlier_sighting_moves_the_start_and_drops_no_link():
    link = {"type": "IS_SUBFUND_OF", "target_subject": "umbrella", "scope": "invented", "properties": {},
            "first_seen": "2026-02-01T00:00:00+00:00"}
    claims = {"sub": {"assertion_id": "a", "source_meta": {"effective_at": "2026-04-01T00:00:00+00:00"}, "relationships": [link]}}
    ends = {"sub": "sub", "umbrella": "umbrella"}
    masters = {"sub": {"kind": "company", "status": "accepted", "profiles": []},
               "umbrella": {"kind": "company", "status": "accepted",
                            "profiles": [{"role": "fund", "valid_from": "2026-03-01T00:00:00+00:00", "valid_to": None}]}}
    edges, reviews = relationships.project(claims, SimpleNamespace(bindings=ends, canonical=ends), masters,
                                           "2026-12-01T00:00:00+00:00", types=TYPES)
    assert reviews == [] and [period["valid_from"] for edge in edges for period in edge["periods"]] == ["2026-02-01T00:00:00+00:00"]
