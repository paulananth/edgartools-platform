"""Each corporate family's ultimate parents follow from its own links and dates alone, so many families cost what they hold."""
import time
from types import SimpleNamespace

from bezalel.mdm import relationships

PARENT, ULTIMATE = "IS_DIRECTLY_CONSOLIDATED_BY", "IS_ULTIMATELY_CONSOLIDATED_BY"
TYPES = {PARENT: {"from": ["company"], "to": ["company"], "hierarchy": True, "one_parent": True, "cycles": "invalid",
                  "ultimate_parent": "accounting-chain-v2", "ultimate_type": ULTIMATE},
         ULTIMATE: {"from": ["company"], "to": ["company"], "hierarchy": True, "one_parent": True, "cycles": "invalid"}}


def ultimate(stated):
    """(company, ultimate parent, from, to) of each calculated period; `stated` holds (child, parent, from, to)."""
    claims = {}
    for number, (child, parent, start, stop) in enumerate(stated):
        claims.setdefault(child, {"assertion_id": f"a{number}", "source_meta": {}, "relationships": []})["relationships"].append(
            {"type": PARENT, "target_subject": parent, "scope": "invented", "valid_from": f"{start}T00:00:00+00:00",
             "valid_to": stop and f"{stop}T00:00:00+00:00", "valid_from_basis": "stated",
             "valid_to_basis": "stated" if stop else None, "properties": {}})
    names = {name: name for child, parent, _, _ in stated for name in (child, parent)}
    edges, _ = relationships.project(claims, SimpleNamespace(bindings=names, canonical=names),
                                     {name: {"kind": "company", "status": "accepted", "profiles": []} for name in names},
                                     "2026-12-01T00:00:00+00:00", types=TYPES)
    return sorted((edge["source_id"], edge["target_id"], period["valid_from"][:10], (period["valid_to"] or "")[:10])
                  for edge in edges if edge.get("derived") for period in edge["periods"])


def test_a_family_keeps_its_own_dates_beside_another():
    first = [("a", "b", "2020-01-01", None), ("b", "c", "2021-01-01", None)]
    second = [("x", "y", "2020-06-01", "2022-01-01")]
    assert ultimate(first + second) == [
        ("a", "b", "2020-01-01", "2021-01-01"), ("a", "c", "2021-01-01", ""), ("b", "c", "2021-01-01", ""),
        ("x", "y", "2020-06-01", "2022-01-01")]


def test_thousands_of_families_with_their_own_dates_take_seconds():
    """8,000 families on 8,000 days: walked together, every day would read every link."""
    stated = [(f"child{n}", f"parent{n}", f"{1990 + n // 336}-{1 + n // 28 % 12:02d}-{1 + n % 28:02d}", None) for n in range(8000)]
    began = time.monotonic()
    found = ultimate(stated)
    assert len(found) == 8000 and time.monotonic() - began < 5
