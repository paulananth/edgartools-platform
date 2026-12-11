"""The waterfall: name-matching passes between two sources' records, strict to loose (ticket 21).

Operator, 2026-09-27: "match on name and address first, if it matches merge
it ... then reduce the fields gradually until you get more merging", with no
jurisdiction test. Each pass compares the name (legal form kept, the right
side's other names counted) and fewer address parts than the one before. It
takes only the records no earlier pass bound, and binds a pair only one to one
in that pass: the left record agrees with exactly one right record, and that
record with exactly one left record.

It runs once over both whole sources, never over what a Stage holds, so load
order cannot change a result: the Name Count carries its answer per left record
(`name_count.py`) and the Merge Stage re-checks each pair on its own rows
(`matching.py`). The proof calls this same function, so it measures what runs.

Which field holds each value is the rules' pair comparison (`rules/mastering/engine-v1.yaml`, `pair_comparisons`):
the name, the addresses in the order tried, the jurisdictions, the right side's identifier and last update, the
reading that counts the right side's names, and the answer's version. A withheld address, or one more than
`over_shared` records use, is compared by its country only.

Each bound pair carries flags the proof samples as their own strata
(operator, 2026-09-28): a conflict in place of incorporation ("They both may
be true"), and a name another candidate also holds.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace

from .names import jurisdictions_agree, jurisdictions_conflict, postal_codes_agree, reference_code
from .quality import withheld
from .store import Conflict

TEST = "waterfall_pass@1"
CONFLICT = "incorporation conflicts"
NOT_UNIQUE = "name held by another candidate"
PARTS = ("street", "city", "postcode", "jurisdiction")


@dataclass(frozen=True)
class Place:
    """An address as a pass compares it. `key` (first street line, 5-digit
    postcode, country) counts how many entities share it."""

    street: frozenset
    city: str
    postcode: str | None
    country: str | None
    key: tuple | None
    jurisdiction: str | None = None  # the record's declared jurisdiction field (ticket 250)


def place(std: dict | None) -> Place:
    """A standardized address (the quality rule's `matching` copy) as a Place."""
    std = std or {}
    lines = [line for part in ("street", "street2") for line in str(std.get(part) or "").split("\n") if line]
    postcode, country = std.get("postcode"), std.get("country")
    key = (lines[0], str(postcode or "")[:5], country or "") if lines else None
    return Place(frozenset(lines), std.get("city") or "", postcode, country, key, std.get("jurisdiction"))


def fit_place(record: dict, matching: dict, names: Iterable[str]) -> Place:
    """The first of `names` the quality rule left fit to match on; else only
    the country of the first address that has one."""
    country = None
    for name in names:
        std = matching.get(name) or {}
        country = country or std.get("country")
        if std.get("street") and not withheld(record, f"matching.{name}"):
            return place(std)
    return place({"country": country})


@dataclass(frozen=True)
class Left:
    id: str
    key: str  # the current name, legal form kept
    place: Place
    jurisdiction: str | None  # as the right side writes a jurisdiction
    country: str | None


@dataclass(frozen=True)
class Right:
    id: str
    keys: frozenset  # the legal and other names, legal form kept
    place: Place
    jurisdiction: str | None
    eligible: bool
    last_update: str
    legal: str = ""  # the legal name's key: the one name the Stage record holds


def field_value(record: dict, field: str):
    """A Stage record's value for one field; None unless it states a value."""
    item = (record.get("fields") or {}).get(field) or {}
    return item.get("value") if item.get("op") == "value" else None


def matching_values(record: dict) -> dict:
    return (record.get("provenance") or {}).get("matching") or {}


def read(record: dict, path: str):
    """A pair comparison's field, as the engine reads it: `matching.<name>` from the matching values, else the
    field's value."""
    if path.startswith("matching."):
        return matching_values(record).get(path.removeprefix("matching."))
    return field_value(record, path)


def normalizer(name: str):
    from .primitives import NORMALIZERS

    if name not in NORMALIZERS:
        raise Conflict(f"A waterfall pass names an unknown normalizer: {name}")
    return NORMALIZERS[name]


def left_of(record: dict, comparison: dict, normalize) -> Left:
    """A left record, as the Stage holds it, as the waterfall reads it (its addresses in the declared order)."""
    table = comparison.get("left_jurisdiction_table")
    stated = read(record, comparison["left_jurisdiction_field"]) if comparison.get("left_jurisdiction_field") else None
    return Left(
        id=record["record_key"],
        key=normalize(read(record, comparison["name_field"])),
        place=fit_place(record, matching_values(record), comparison["left_address_fields"]),
        jurisdiction=reference_code(stated, table) if table else stated,
        country=read(record, comparison["left_country_field"]),
    )


def right_of(record: dict, keys: frozenset, comparison: dict, normalize, *, eligible: bool) -> Right:
    """A right record, as the Stage holds it, as the waterfall reads it. `keys` are its legal and other names (the
    Stage record carries only the legal one); `eligible` is the rule's own eligibility test."""
    legal = normalize(read(record, comparison["name_field"]))
    jurisdiction = comparison.get("right_jurisdiction_field")
    return Right(
        id=(record.get("identifiers") or {}).get(comparison["identifier_namespace"]),
        keys=keys | {legal} - {""},
        place=fit_place(record, matching_values(record), comparison["right_address_fields"]),
        jurisdiction=read(record, jurisdiction) if jurisdiction else None,
        eligible=eligible,
        last_update=read(record, comparison["right_last_update_field"]) or "",
        legal=legal,
    )


def record(key: str, fields: dict, matching: dict, quality: dict | None, identifiers: dict | None = None) -> dict:
    """Mapped values in the shape the Stage holds a record, so the name count
    reads every record as the Merge Stage reads its own rows."""
    return {"record_key": key, "identifiers": identifiers or {},
            "fields": {name: {"op": "value", "value": v} for name, v in fields.items()},
            "provenance": {"matching": matching, "quality": quality or {}}}


def spec(policy: dict, kind: str = "company") -> dict:
    """The passes, in the order the kind's rules declare them, with the one pair comparison, over-shared threshold,
    pair of name normalizers and eligibility they all state."""
    from .catalog import CATALOG

    passes, shared, eligibility, compared = [], set(), set(), set()
    for rule in (policy.get("kinds") or {}).get(kind, {}).get("rules") or []:
        tests = {t["primitive"]: t.get("args") or {} for t in rule.get("when") or []}
        if TEST not in tests:
            continue
        args = tests[TEST]
        if not {"pass", "compare", "over_shared", "left_normalizer", "right_normalizer"} <= set(args):
            raise Conflict(f"Waterfall rule {rule.get('rule_id')} must state its pass, parts, threshold and normalizers")
        name = rule.get("pair_comparison", CATALOG["default_pair_comparison"])
        if name not in CATALOG["pair_comparisons"]:
            raise Conflict(f"Waterfall rule {rule.get('rule_id')} names an unknown pair comparison")
        passes.append({"pass": args["pass"], "compare": args["compare"], "rule_id": rule["rule_id"]})
        shared.add(args["over_shared"])
        compared.add((name, args["left_normalizer"], args["right_normalizer"]))
        found = tests.get(CATALOG["pair_comparisons"][name]["eligibility_test"]) or {}
        eligibility.add((tuple(found.get("entity_statuses") or ()),
                         tuple(found.get("refused_registration_statuses") or ())))
    if (len({p["pass"] for p in passes}) != len(passes) or len(shared) > 1 or len(eligibility) > 1
            or len(compared) > 1):
        raise Conflict("Waterfall passes must be unique and state one threshold, comparison, normalizers and eligibility")
    statuses, refused = next(iter(eligibility)) if eligibility else ((), ())
    name, left, right = next(iter(compared)) if compared else (CATALOG["default_pair_comparison"], None, None)
    comparison = CATALOG["pair_comparisons"][name]
    return {"version": comparison["waterfall_version"], "comparison": comparison, "passes": passes,
            "over_shared": next(iter(shared)) if shared else None, "left_normalizer": left, "right_normalizer": right,
            "entity_statuses": list(statuses), "refused_registration_statuses": list(refused)}


def eligible(values: dict, spec: dict) -> bool:
    """A right record's status and registration status against the passes' eligibility test."""
    comparison = spec["comparison"]
    return (values.get(comparison["status_field"]) in spec["entity_statuses"]
            and values.get(comparison["registration_status_field"]) not in spec["refused_registration_statuses"])


def count_addresses(places: Iterable[Place]) -> Counter:
    return Counter(p.key for p in places if p.key)


def agrees(left: Place, right: Place, compare: list | None) -> bool:
    """Whether two places agree on a pass's parts. `None`: the name alone;
    `[]`: the country alone. A part given as a list agrees when any one of
    its parts does ("name and city or postcode": the city or the postcode; operator, 2026-10-30)."""
    if compare is None:
        return True
    if not left.country or left.country != right.country:
        return False
    return all(any(_part_agrees(left, right, one) for one in (part if isinstance(part, list) else [part]))
               for part in compare)


def _part_agrees(left: Place, right: Place, part: str) -> bool:
    if part == "street":
        return bool(left.street & right.street)
    if part == "city":
        return bool(left.city) and left.city == right.city
    if part == "postcode":
        return postal_codes_agree(left.postcode, left.country, right.postcode, right.country)
    if part == "jurisdiction":
        return jurisdictions_agree(left.jurisdiction, right.jurisdiction)
    raise ValueError(f"A pass compares an unknown address part: {part}")


def _with_jurisdiction(p: Place, jurisdiction: str | None) -> Place:
    return replace(p, jurisdiction=p.jurisdiction or jurisdiction)


def _usable(p: Place, counts: Counter, over_shared: int) -> Place:
    if p.key and counts[p.key] > over_shared:
        return place({"country": p.country})
    return p


def assign(
    lefts: Iterable[Left],
    rights: Iterable[Right],
    passes: list[dict],
    *,
    address_counts: Counter,
    over_shared: int,
    answer: str,
) -> dict[str, dict]:
    """Left id -> the right id the passes bind it to (under `answer`, the pair comparison's waterfall identifier
    field), the pass, the right record's last update and the flags. `address_counts` counts every record of both
    whole sources, not only those given here."""
    lefts = {f.id: f for f in lefts}
    rights = {e.id: e for e in rights}
    by_key, holders = defaultdict(set), defaultdict(set)
    for f in lefts.values():
        by_key[f.key].add(f.id)
    for e in rights.values():
        for key in e.keys:
            holders[key].add(e.id)
    left_place = {c: _with_jurisdiction(_usable(f.place, address_counts, over_shared), f.jurisdiction)
                  for c, f in lefts.items()}
    right_place = {r: _with_jurisdiction(_usable(e.place, address_counts, over_shared), e.jurisdiction)
                   for r, e in rights.items()}
    found: dict[str, dict] = {}
    taken: set[str] = set()
    for step in passes:
        proposals, claims = defaultdict(set), defaultdict(set)
        for left_id, f in sorted(lefts.items()):
            if left_id in found or not f.key:
                continue
            for right_id in holders.get(f.key, ()):
                e = rights[right_id]
                if right_id in taken or not e.eligible:
                    continue
                if agrees(left_place[left_id], right_place[right_id], step["compare"]):
                    proposals[left_id].add(right_id)
                    claims[right_id].add(left_id)
        for left_id, right_ids in sorted(proposals.items()):
            if len(right_ids) != 1 or len(claims[next(iter(right_ids))]) != 1:
                continue
            right_id = next(iter(right_ids))
            f, e = lefts[left_id], rights[right_id]
            flags = []
            if jurisdictions_conflict(f.jurisdiction, e.jurisdiction, left_country=f.country):
                flags.append(CONFLICT)
            if len(by_key[f.key]) > 1 or sum(rights[h].eligible for h in holders[f.key]) > 1:
                flags.append(NOT_UNIQUE)
            found[left_id] = {answer: right_id, "last_update": e.last_update, "pass": step["pass"], "flags": flags,
                              "key": f.key, "via": "legal name" if e.legal == f.key else "other name"}
            taken.add(right_id)
    return found
